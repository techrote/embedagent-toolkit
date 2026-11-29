#include "sequencer.hpp"
#include <cstdlib>
#include <iostream>
#include <string>
using namespace resetaboot;
#define CHECK(x) do { if (!(x)) { std::cerr << "FAIL line " << __LINE__ << ": " << #x << "\n"; std::exit(1); } } while (0)
Command cmd(const char* s) { Command c{}; CHECK(parse(s,c)); return c; }
bool off(const Sequencer& s) { for (auto l:s.lines()) if(l.reset||l.boot)return false; return true; }
int main() {
    Command c{};
    for (auto bad: {"", "0 RESET 1", "01 BOOT 1", "4294967296 BOOT 1", "1 BOOT 0", "1 BOOT 9", "1 BOOT -1", "1 BOOT 01", "1  BOOT 1", "1 BOOT 1 ", "1 RESET", "1 HOLD 1", "1 PING ALL", "1 PING\r", "1\tPING", "1 RELEASE 0", "1 POWER 1"})
        CHECK(!parse(bad,c));
    CHECK(!parse(std::string(65,'X'),c));
    CHECK(parse("4294967295 RELEASE ALL",c) && c.id == 4294967295u && c.channel==0);
    Event ev{};
    Sequencer disabled;
    CHECK(off(disabled)); CHECK(!disabled.tick(0,ev));
    CHECK(disabled.submit(cmd("1 BOOT 1"),0).result==Result::disabled);
    CHECK(off(disabled));
    Sequencer s(0x03);
    CHECK(!s.tick(10,ev));
    CHECK(s.submit(cmd("1 BOOT 1"),10).result==Result::started);
    CHECK(s.lines()[0].boot && !s.lines()[0].reset && !s.lines()[1].boot);
    CHECK(s.submit(cmd("1 BOOT 1"),10).result==Result::stale);
    CHECK(s.submit(cmd("2 RESET 2"),10).result==Result::busy);
    CHECK(!s.tick(109,ev) && !s.lines()[0].reset);
    CHECK(!s.tick(110,ev) && s.lines()[0].reset && s.lines()[0].boot);
    CHECK(!s.tick(209,ev) && s.lines()[0].reset);
    CHECK(!s.tick(210,ev) && !s.lines()[0].reset && s.lines()[0].boot);
    CHECK(!s.tick(309,ev) && s.lines()[0].boot);
    CHECK(s.tick(310,ev) && ev.result==Result::complete && ev.id==1 && off(s));
    CHECK(s.submit(cmd("3 RESET 2"),310).result==Result::started);
    CHECK(s.lines()[1].reset && !s.lines()[0].reset && !s.lines()[1].boot);
    CHECK(s.submit(cmd("4 RELEASE 1"),310).aborted_id==0 && s.lines()[1].reset);
    CHECK(s.tick(410,ev) && ev.result==Result::complete && ev.id==3 && off(s));
    CHECK(s.submit(cmd("5 BOOT 1"),410).result==Result::started);
    CHECK(s.submit(cmd("1 RELEASE ALL"),410).aborted_id==5 && off(s));
    CHECK(s.submit(cmd("1 HELLO"),410).result==Result::ok && s.high_water()==5);
    CHECK(s.high_water()==5 && s.submit(cmd("5 BOOT 1"),410).result==Result::stale);
    CHECK(s.submit(cmd("6 BOOT 1"),410).result==Result::started);
    CHECK(s.tick(561,ev) && ev.result==Result::aborted && off(s));
    CHECK(s.submit(cmd("7 RESET 1"),561).result==Result::started);
    CHECK(s.tick(560,ev) && ev.result==Result::clock_fault && off(s));
    CHECK(!s.tick(562,ev));
    CHECK(s.submit(cmd("8 RESET 1"),562).result==Result::clock_fault && off(s));
    CHECK(s.submit(cmd("9 STATUS 1"),562).result==Result::ok);
    Sequencer delayed(1);
    CHECK(!delayed.tick(0,ev));
    CHECK(delayed.submit(cmd("1 BOOT 1"),0).result==Result::started);
    CHECK(!delayed.tick(149,ev) && delayed.lines()[0].reset);
    CHECK(!delayed.tick(249,ev) && !delayed.lines()[0].reset);
    CHECK(!delayed.tick(348,ev) && delayed.lines()[0].boot);
    CHECK(delayed.tick(349,ev) && ev.result==Result::complete && off(delayed));
    CHECK(delayed.submit({2,Op::reset,0},349).result==Result::invalid);
    CHECK(delayed.submit({2,Op::reset,9},349).result==Result::invalid);
    CHECK(delayed.submit({2,Op::reset,1},350).result==Result::clock_fault && off(delayed));
    std::cout << "PASS: parser, default disabled, phase timing, contention, replay, release, late tick, clock fault, isolation\n";
}
