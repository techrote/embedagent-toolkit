#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string_view>

namespace resetaboot {
constexpr std::size_t channels = 8;
constexpr std::size_t max_frame = 64;
enum class Op { hello, ping, list, status, reset, boot, release };
enum class Result { ok, started, complete, released, aborted, disabled, busy, stale, invalid, clock_fault };
struct Command { std::uint32_t id{}; Op op{}; std::uint8_t channel{}; }; // zero = no target or RELEASE ALL
struct Event { std::uint32_t id{}; std::uint8_t channel{}; Result result{Result::ok}; std::uint32_t aborted_id{}; };
struct Lines { bool reset{}, boot{}; }; // true = commanded assertion, not measured state

inline bool canonical_uint(std::string_view s, std::uint32_t& value) {
    if (s.empty() || s.front() < '1' || s.front() > '9') return false;
    std::uint32_t n = 0;
    for (char c : s) {
        if (c < '0' || c > '9') return false;
        const auto d = static_cast<std::uint32_t>(c - '0');
        if (n > (std::numeric_limits<std::uint32_t>::max() - d) / 10) return false;
        n = n * 10 + d;
    }
    value = n; return true;
}
inline bool parse(std::string_view line, Command& out) {
    if (line.empty() || line.size() > max_frame) return false;
    for (char c : line) if (c < ' ' || c > '~') return false;
    const auto p = line.find(' ');
    if (p == std::string_view::npos) return false;
    Command c{};
    if (!canonical_uint(line.substr(0,p),c.id)) return false;
    const auto tail = line.substr(p+1);
    const auto q = tail.find(' ');
    const auto verb = tail.substr(0,q);
    const bool has_arg = q != std::string_view::npos;
    const auto arg = has_arg ? tail.substr(q+1) : std::string_view{};
    if (verb == "HELLO") c.op = Op::hello;
    else if (verb == "PING") c.op = Op::ping;
    else if (verb == "LIST") c.op = Op::list;
    else if (verb == "STATUS") c.op = Op::status;
    else if (verb == "RESET") c.op = Op::reset;
    else if (verb == "BOOT") c.op = Op::boot;
    else if (verb == "RELEASE") c.op = Op::release;
    else return false;
    if (c.op == Op::hello || c.op == Op::ping || c.op == Op::list) {
        if (has_arg) return false;
    } else {
        if (!has_arg) return false;
        if (c.op == Op::release && arg == "ALL") c.channel = 0;
        else {
            std::uint32_t n{};
            if (!canonical_uint(arg,n) || n > channels) return false;
            c.channel = static_cast<std::uint8_t>(n);
        }
    }
    out = c; return true;
}

class Sequencer {
public:
    // Provisioned mask immutable for instance; default all channels disabled.
    explicit Sequencer(std::uint8_t enabled_mask = 0) : enabled_(enabled_mask) {}
    const std::array<Lines, channels>& lines() const { return lines_; }
    std::uint32_t high_water() const { return high_; }
    bool enabled(std::uint8_t ch) const {
        return ch >= 1 && ch <= channels && ((enabled_ >> (ch-1)) & 1u);
    }
    bool active() const { return active_id_ != 0; }
    // Adapter calls tick BEFORE processing each frame and on a nonblocking schedule.
    // Return true if terminal event emitted; no intermediate event.
    bool tick(std::uint64_t now, Event& event) {
        if (have_clock_ && now < last_) {
            faulted_ = true;
            if (active()) { event = finish(Result::clock_fault); return true; }
            clear(); return false;
        }
        have_clock_ = true; last_ = now;
        if (!active()) return false;
        if (now - start_ >= 500 || now - phase_start_ > 150) {
            event = finish(Result::aborted); return true;
        }
        if (now - phase_start_ < 100) return false;
        auto& l = lines_[active_ch_-1];
        if (phase_ == Phase::reset_low || phase_ == Phase::boot_settle) {
            event = finish(Result::complete); return true;
        }
        if (phase_ == Phase::boot_pre) { l.reset = true; phase_ = Phase::boot_reset; }
        else { l.reset = false; phase_ = Phase::boot_settle; }
        phase_start_ = now;
        return false;
    }
    // Call only after tick(now); independently reject untrusted invalid command shapes.
    Event submit(Command c, std::uint64_t now) {
        Event e{c.id,c.channel,Result::invalid,0};
        if (!valid(c)) return e;
        if (c.op == Op::release) {
            if (c.id > high_) high_ = c.id;
            if (active() && (c.channel == 0 || c.channel == active_ch_)) {
                e.aborted_id = active_id_; finish(Result::aborted);
            }
            if (c.channel == 0) clear(); else lines_[c.channel-1] = {};
            e.result = Result::released; return e;
        }
        if (c.op == Op::hello) { e.result = Result::ok; return e; }
        if (c.id <= high_) { e.result = Result::stale; return e; }
        high_ = c.id;
        if (c.op == Op::ping || c.op == Op::list || c.op == Op::status) {
            e.result = Result::ok; return e;
        }
        if (faulted_ || !have_clock_ || now != last_) { e.result = Result::clock_fault; return e; }
        if (!enabled(c.channel)) { e.result = Result::disabled; return e; }
        if (active()) { e.result = Result::busy; return e; }
        clear(); active_id_ = c.id; active_ch_ = c.channel; start_ = phase_start_ = now;
        if (c.op == Op::reset) { lines_[c.channel-1].reset = true; phase_ = Phase::reset_low; }
        else { lines_[c.channel-1].boot = true; phase_ = Phase::boot_pre; }
        e.result = Result::started; return e;
    }
private:
    enum class Phase { idle, reset_low, boot_pre, boot_reset, boot_settle };
    bool valid(Command c) const {
        if (c.id == 0 || c.channel > channels) return false;
        switch(c.op) {
            case Op::hello: case Op::ping: case Op::list: return c.channel == 0;
            case Op::status: case Op::reset: case Op::boot: return c.channel != 0;
            case Op::release: return true;
        }
        return false;
    }
    void clear() { for (auto& l : lines_) l = {}; }
    Event finish(Result r) {
        Event e{active_id_,active_ch_,r,0};
        clear(); active_id_=0; active_ch_=0; phase_=Phase::idle;
        return e;
    }
    const std::uint8_t enabled_;
    std::array<Lines, channels> lines_{};
    std::uint32_t high_{}, active_id_{};
    std::uint8_t active_ch_{};
    std::uint64_t last_{}, start_{}, phase_start_{};
    bool have_clock_{}, faulted_{};
    Phase phase_{Phase::idle};
};
} // namespace resetaboot
