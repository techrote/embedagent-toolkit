#pragma once
#include "sequencer.hpp"

namespace resetaboot {
// Entire invalid/oversize line is discarded through LF; a suffix never becomes a request.
// Accept exactly one optional CR immediately before LF. No allocation or blocking I/O.
class Framer {
public:
    enum class Outcome { pending, command, invalid };
    Outcome push(unsigned char byte, Command& command) {
        if (byte == '\n') {
            bool ok = !bad_ && parse(std::string_view(buffer_.data(), used_), command);
            used_ = 0; bad_ = false; cr_ = false;
            return ok ? Outcome::command : Outcome::invalid;
        }
        if (bad_) return Outcome::pending;
        if (cr_) { bad_ = true; return Outcome::pending; }
        if (byte == '\r') { cr_ = true; return Outcome::pending; }
        if (byte < 0x20 || byte > 0x7e || used_ == buffer_.size()) {
            bad_ = true; return Outcome::pending;
        }
        buffer_[used_++] = static_cast<char>(byte);
        return Outcome::pending;
    }
    bool in_progress() const { return used_ != 0 || bad_ || cr_; }
    void discard_until_lf() { if (in_progress()) bad_ = true; }
    void reset() { used_ = 0; bad_ = false; cr_ = false; }
private:
    std::array<char,max_frame> buffer_{};
    std::size_t used_{};
    bool bad_{}, cr_{};
};
} // namespace resetaboot
