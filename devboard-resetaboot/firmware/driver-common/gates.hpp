#pragma once
#include "sequencer.hpp"

namespace resetaboot::driver {
// All calls occur in one owner task. Pin numbers are NOT derived from channel IDs.
enum class Gate { en, boot };
template<class Pins> class Gates {
    Pins& pins_;
    const bool enabled_;
    bool ready_{}, fault_{};
    Lines commanded_{};
    bool fail() {
        // Try both independently, then high-Z with external pulldowns. No physical guarantee.
        pins_.level(Gate::en,false);
        pins_.level(Gate::boot,false);
        pins_.disable(Gate::en);
        pins_.disable(Gate::boot);
        commanded_={}; fault_=true; ready_=false; return false;
    }
    bool change(Gate g,bool level) {
        if(!pins_.level(g,level)) return fail();
        if(g==Gate::en) commanded_.reset=level; else commanded_.boot=level;
        return true;
    }
public:
    Gates(Pins& pins,bool enabled):pins_(pins),enabled_(enabled){}
    bool init() {
        if(!enabled_) return true; // zero GPIO calls
        if(!pins_.level(Gate::en,false) || !pins_.level(Gate::boot,false) ||
           !pins_.enable(Gate::en) || !pins_.enable(Gate::boot)) return fail();
        ready_=true; return true;
    }
    bool apply(Lines want) {
        if(fault_) return false;
        if(!enabled_) return !want.reset && !want.boot;
        if(!ready_) return false;
        // Release EN first, then BOOT; assert BOOT first, then EN.
        if(commanded_.reset && !want.reset && !change(Gate::en,false)) return false;
        if(commanded_.boot && !want.boot && !change(Gate::boot,false)) return false;
        if(!commanded_.boot && want.boot && !change(Gate::boot,true)) return false;
        if(!commanded_.reset && want.reset && !change(Gate::en,true)) return false;
        return true;
    }
    void stop() { if(enabled_) fail(); }
    Lines commanded() const { return commanded_; } // not readback; invalid after fault
};
}
