#pragma once
#include "framer.hpp"
#include <array>
#include <cstring>
#include <string_view>

namespace resetaboot::driver {
enum class Profile { fixture, supervisor };
struct Receipt {
    Event event{};
    const char* override_result{};
    std::uint32_t high{}, active{};
    Lines commanded{};
    bool terminal{true};
    bool enabled{};
    const char* ticket{};
};
// IO: apply(Lines), stop(), send(Receipt), new_ticket(char (&)[17]).
// send must be bounded/nonblocking; any failure is latched, never retry.
// Profile v2 is deliberately separate from the diagnostic v1 contract.
template<class IO> class Controller {
    IO& io_;
    const Profile profile_;
    const bool enabled_;
    Sequencer seq_;
    std::array<char,96> frame_{};
    std::size_t used_{};
    bool discard_{true}, partial_{}, have_clock_{}, failed_{}, grant_{}, fixture_boot_{};
    std::uint64_t frame_start_{}, last_{}, grant_start_{};
    std::uint32_t active_{};
    char ticket_[17]{};
    Lines lines() const {
        auto l=seq_.lines()[0];
        if(profile_==Profile::fixture && fixture_boot_) return {false,l.reset};
        return l;
    }
    void clear_model() {
        if(active_) seq_.submit({1,Op::release,0},last_);
        active_=0; grant_=false; ticket_[0]='\0';
    }
    void fail() {
        clear_model(); io_.stop(); failed_=true;
    }
    bool apply() {
        if(!io_.apply(lines())) { fail(); return false; }
        return true;
    }
    bool send(Event e,const char* override_result=nullptr,bool disclose=false) {
        if(failed_) return false;
        Receipt r{e,override_result,seq_.high_water(),active_,lines(),
                  e.result!=Result::started,enabled_,disclose?ticket_:""};
        if(!io_.send(r)) { fail(); return false; }
        return true;
    }
    void invalidate() {
        grant_=false; ticket_[0]='\0';
        if(active_) {
            const auto id=active_;
            seq_.submit({1,Op::release,0},last_);
            active_=0;
            if(apply()) send({id,1,Result::aborted,0});
        }
    }
    static bool parse_body(std::string_view body,Command& c) {
        Framer f;
        for(unsigned char b:body) {
            if(f.push(b,c)!=Framer::Outcome::pending) return false;
        }
        return f.push('\n',c)==Framer::Outcome::command;
    }
    void handle(std::string_view line,std::uint64_t now) {
        if(line.empty()) { invalidate(); return; }
        if(line.back()=='\r') line.remove_suffix(1);
        if(line.find('\r')!=std::string_view::npos) { invalid(); return; }
        if(line.substr(0,5)!="RAB2 ") { invalid(); return; }
        line.remove_prefix(5);
        auto split=line.find(' ');
        if(split==std::string_view::npos) { invalid(); return; }
        const auto token=line.substr(0,split);
        const auto body=line.substr(split+1);
        Command c{};
        bool pulse=false, pulse_boot=false;
        const auto p=body.find(' ');
        if(profile_==Profile::fixture && p!=std::string_view::npos) {
            auto tail=body.substr(p+1);
            if(tail=="PULSE_EN 1" || tail=="PULSE_BOOT 1") {
                pulse=canonical_uint(body.substr(0,p),c.id);
                pulse_boot=tail=="PULSE_BOOT 1";
                c.op=Op::reset; c.channel=1;
            }
        }
        if(!pulse && !parse_body(body,c)) { invalid(); return; }
        if(c.op==Op::hello) {
            if(token!="-") { invalid(); return; }
            if(active_) { send({c.id,0,Result::busy,0}); return; }
            io_.new_ticket(ticket_);
            if(std::strlen(ticket_)!=16) { fail(); return; }
            grant_=true; grant_start_=now;
            send(seq_.submit(c,now),nullptr,true); return;
        }
        if(ticket_[0]=='\0' || token!=ticket_) {
            send({c.id,c.channel,Result::invalid,0},"SESSION_REQUIRED"); return;
        }
        const bool actuate=c.op==Op::reset || c.op==Op::boot;
        if(actuate && ((profile_==Profile::fixture && !pulse) ||
                      (profile_==Profile::supervisor && pulse))) {
            send({c.id,c.channel,Result::invalid,0},"PROFILE_REFUSED"); return;
        }
        if(actuate && (!grant_ || now-grant_start_>=2000)) {
            send({c.id,c.channel,Result::invalid,0},"FRESH_HELLO_REQUIRED"); return;
        }
        if(actuate) grant_=false; // single-use, including rejected attempts
        const auto e=seq_.submit(c,now);
        if(e.result==Result::started) { active_=c.id; fixture_boot_=pulse_boot; }
        if(e.aborted_id) active_=0;
        if(!apply()) return;
        // RELEASE first clears both GPIOs; old operation receives exactly one terminal event.
        if(e.aborted_id && !send({e.aborted_id,1,Result::aborted,0})) return;
        send(e);
    }
    void invalid() {
        invalidate();
        send({0,0,Result::invalid,0},"INVALID_FRAME");
    }
public:
    Controller(IO& io,Profile p,bool enabled):io_(io),profile_(p),enabled_(enabled),seq_(enabled?1:0){}
    bool failed() const { return failed_; }
    void transport_fault() { if(!failed_) fail(); }
    void tick(std::uint64_t now) {
        if(failed_) return;
        if(have_clock_ && now<last_) {
            Event e{}; seq_.tick(now,e);
            fail(); return; // ambiguous terminal; no false receipt
        }
        have_clock_=true; last_=now;
        Event e{};
        const bool terminal=seq_.tick(now,e);
        if(terminal) active_=0;
        if(!apply()) return; // apply intermediate phase before receipts
        if(terminal && !send(e)) return;
        if(partial_ && now-frame_start_>=100) {
            used_=0; partial_=false; discard_=true;
            invalid(); // discard through LF, never reinterpret suffix
        }
    }
    void feed(unsigned char b,std::uint64_t now) {
        tick(now);
        if(failed_) return;
        if(discard_) {
            if(b=='\n') { discard_=false; used_=0; partial_=false; }
            return;
        }
        if(b=='\n') {
            const std::string_view line(frame_.data(),used_);
            used_=0; partial_=false;
            handle(line,now); return;
        }
        if(!partial_) { partial_=true; frame_start_=now; }
        if(used_==frame_.size() || (b!='\r' && (b<0x20 || b>0x7e))) {
            discard_=true; used_=0; partial_=false; invalid(); return;
        }
        frame_[used_++]=static_cast<char>(b);
    }
};
}
