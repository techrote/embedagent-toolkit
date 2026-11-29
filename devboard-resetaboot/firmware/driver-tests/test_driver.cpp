#include "controller.hpp"
#include "gates.hpp"
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>
using namespace resetaboot;
using namespace resetaboot::driver;
#define CHECK(x) do { if(!(x)) { std::cerr << __LINE__ << ": " << #x << '\n'; std::exit(1); } } while(false)
struct Pins {
    std::vector<std::string> calls;
    bool fail{};
    bool level(Gate g,bool high) {
        calls.push_back(std::string(g==Gate::en?"en":"boot")+(high?"+":"-"));
        if(fail && high) return false;
        return true;
    }
    bool enable(Gate g) { calls.push_back(g==Gate::en?"en-out":"boot-out"); return true; }
    void disable(Gate g) { calls.push_back(g==Gate::en?"en-z":"boot-z"); }
};
struct Seen { Event e; std::string name,ticket; Lines lines; bool terminal; };
struct IO {
    Pins p;
    Gates<Pins> gates;
    bool tx_fail{};
    unsigned tickets{};
    std::vector<Seen> seen;
    explicit IO(bool enabled):gates(p,enabled) { CHECK(gates.init()); }
    bool apply(Lines l) { return gates.apply(l); }
    void stop() { gates.stop(); }
    void new_ticket(char (&out)[17]) {
        ++tickets;
        std::memcpy(out,tickets==1?"0123456789abcdef":"fedcba9876543210",17);
    }
    bool send(const Receipt& r) {
        if(tx_fail) return false;
        seen.push_back({r.event,r.override_result?r.override_result:"",r.ticket,r.commanded,r.terminal});
        return true;
    }
};
using C=Controller<IO>;
void input(C& c,std::string_view s,std::uint64_t t) {
    for(unsigned char b:s) c.feed(b,t);
}
void hello(C& c,IO& io,std::uint64_t t=0) {
    input(c,"\nRAB2 - 1 HELLO\n",t);
    CHECK(io.seen.back().e.result==Result::ok);
    CHECK(io.seen.back().ticket=="0123456789abcdef");
}
std::string msg(std::string_view b) { return "RAB2 0123456789abcdef "+std::string(b)+"\n"; }
void pulse_tests() {
    IO io(true); C c(io,Profile::fixture,true);
    CHECK((io.p.calls==std::vector<std::string>{"en-","boot-","en-out","boot-out"}));
    input(c,"RAB2 0123456789abcdef 2 PULSE_EN 1\n",0); // unsynced; discard
    CHECK(io.seen.empty());
    hello(c,io,1);
    input(c,msg("2 RESET 1"),2);
    CHECK(io.seen.back().name=="PROFILE_REFUSED");
    CHECK(io.seen.back().ticket.empty());
    input(c,msg("2 PULSE_EN 1"),3);
    CHECK(io.seen.back().e.result==Result::started && !io.seen.back().terminal);
    CHECK(io.gates.commanded().reset && !io.gates.commanded().boot);
    c.tick(102); CHECK(io.gates.commanded().reset);
    c.tick(103); CHECK(!io.gates.commanded().reset);
    CHECK(io.seen.back().e.result==Result::complete && io.seen.back().terminal);
    input(c,msg("2 PULSE_EN 1"),104); CHECK(io.seen.back().name=="FRESH_HELLO_REQUIRED");
    input(c,"RAB2 - 1 HELLO\n",105);
    input(c,"RAB2 fedcba9876543210 2 PULSE_BOOT 1\n",106);
    CHECK(io.seen.back().e.result==Result::stale);
    input(c,"RAB2 - 1 HELLO\n",107);
    input(c,"RAB2 fedcba9876543210 3 PULSE_BOOT 1\n",108);
    CHECK(!io.gates.commanded().reset && io.gates.commanded().boot);
    input(c,"RAB2 - 1 HELLO\n",109);
    CHECK(io.seen.back().e.result==Result::busy);
    c.tick(209); CHECK(!io.gates.commanded().boot);
}
void sequencing() {
    // Enabled supervisor exercised in mocks only; delivered C3 image is hard disabled.
    IO io(true); C c(io,Profile::supervisor,true); hello(c,io);
    input(c,msg("2 BOOT 1"),1);
    CHECK(!io.gates.commanded().reset && io.gates.commanded().boot);
    c.tick(100); CHECK(!io.gates.commanded().reset);
    c.tick(101); CHECK(io.gates.commanded().reset && io.gates.commanded().boot);
    c.tick(201); CHECK(!io.gates.commanded().reset && io.gates.commanded().boot);
    c.tick(301); CHECK(!io.gates.commanded().boot);
    CHECK((io.p.calls==std::vector<std::string>{"en-","boot-","en-out","boot-out","boot+","en+","en-","boot-"}));
    CHECK(io.seen.back().e.result==Result::complete);
    IO a(true); C b(a,Profile::supervisor,true); hello(b,a);
    input(b,msg("2 BOOT 1"),0); b.tick(100);
    input(b,msg("1 RELEASE 2"),101); CHECK(a.gates.commanded().reset && a.gates.commanded().boot);
    input(b,msg("1 RELEASE ALL"),102);
    CHECK(!a.gates.commanded().reset && !a.gates.commanded().boot);
    CHECK(a.seen[a.seen.size()-2].e.id==2 && a.seen[a.seen.size()-2].e.result==Result::aborted);
    CHECK(a.seen.back().e.result==Result::released);
    CHECK(a.p.calls[a.p.calls.size()-2]=="en-" && a.p.calls.back()=="boot-");
    auto count=a.seen.size(); b.tick(999); CHECK(a.seen.size()==count);
}
void faults() {
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,msg("2 PULSE_EN 1"),1); c.tick(152);
      CHECK(io.seen.back().e.result==Result::aborted && !io.gates.commanded().reset); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,msg("2 PULSE_EN 1"),10); c.tick(9);
      CHECK(c.failed() && !io.gates.commanded().reset && io.p.calls.back()=="boot-z"); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      io.tx_fail=true; input(c,msg("2 PULSE_EN 1"),1);
      CHECK(c.failed() && !io.gates.commanded().reset && io.seen.size()==1); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,msg("2 PULSE_BOOT 1"),1); io.tx_fail=true; c.tick(101);
      CHECK(c.failed() && !io.gates.commanded().boot && io.seen.size()==2); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      io.p.fail=true; input(c,msg("2 PULSE_EN 1"),1);
      CHECK(c.failed() && !io.gates.commanded().reset && io.seen.size()==1); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,msg("2 PULSE_EN 1"),1); c.transport_fault();
      CHECK(c.failed() && !io.gates.commanded().reset); }
}
void framing_and_disabled() {
    { IO io(false); C c(io,Profile::supervisor,false); hello(c,io);
      input(c,msg("2 RESET 1"),1); CHECK(io.seen.back().e.result==Result::disabled && io.p.calls.empty()); }
    { IO io(true); C c(io,Profile::supervisor,true); hello(c,io);
      input(c,msg("2 RESET 2"),1); CHECK(io.seen.back().e.result==Result::disabled && io.p.calls.size()==4); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,msg("2 PULSE_EN 1"),2000); CHECK(io.seen.back().name=="FRESH_HELLO_REQUIRED" && io.p.calls.size()==4); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,"RAB2 0123456789abcdef 2 PULSE_",1); c.tick(101); input(c,"EN 1\n",102);
      CHECK(io.p.calls.size()==4 && io.seen.back().name=="INVALID_FRAME");
      input(c,msg("3 PULSE_EN 1"),103); CHECK(io.seen.back().name=="SESSION_REQUIRED"); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,std::string(120,'x')+msg("2 PULSE_EN 1"),1);
      CHECK(io.p.calls.size()==4 && io.seen.back().name=="INVALID_FRAME"); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,"RAB2 0123456789abcdef 2 PULSE_EN 1\r\r\n",1);
      CHECK(io.seen.back().name=="INVALID_FRAME" && io.p.calls.size()==4); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,msg("2 PULSE_EN 1"),1); input(c,"bad\n",2);
      CHECK(io.seen[io.seen.size()-2].e.result==Result::aborted);
      CHECK(!io.gates.commanded().reset); }
    { IO io(true); C c(io,Profile::fixture,true); hello(c,io);
      input(c,"RAB2 aaaaaaaaaaaaaaaa 2 PULSE_EN 1\n",1);
      CHECK(io.seen.back().name=="SESSION_REQUIRED" && io.seen.back().ticket.empty() && io.p.calls.size()==4); }
}
int main() {
    pulse_tests(); sequencing(); faults(); framing_and_disabled();
    std::cout<<"driver adapter mock assertions passed\n";
}
