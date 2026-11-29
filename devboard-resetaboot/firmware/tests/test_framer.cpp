#include "framer.hpp"
#include <cstdlib>
#include <iostream>
#include <string>
using namespace resetaboot;
#define CHECK(x) do { if (!(x)) { std::cerr << "FAIL line " << __LINE__ << ": " << #x << "\n"; std::exit(1); } } while (0)
using O = Framer::Outcome;
int main() {
    Framer f; Command c{};
    auto feed = [&](const std::string& bytes, O end) {
        CHECK(!bytes.empty());
        for (std::size_t i=0;i<bytes.size();++i)
            CHECK(f.push(static_cast<unsigned char>(bytes[i]),c)==(i+1==bytes.size()?end:O::pending));
    };
    feed("1 HEL",O::pending); feed("LO\r\n",O::command); CHECK(c.id==1 && c.op==Op::hello);
    feed("2 BOOT 1\n",O::command); CHECK(c.id==2 && c.channel==1 && c.op==Op::boot);
    feed("\n",O::invalid); feed("3 PING\r\r\n",O::invalid);
    feed("3 PING\rX\n",O::invalid);
    feed(std::string(65,'X')+"4 RESET 1\n",O::invalid);
    feed(std::string("4 PING\0",7)+"5 BOOT 1\n",O::invalid);
    feed(std::string(1,static_cast<char>(0xff))+"5 BOOT 1\n",O::invalid);
    feed("6 PING\n",O::command); CHECK(c.id==6);
    feed("7 BO",O::pending); f.reset(); feed("8 LIST\n",O::command); CHECK(c.id==8 && c.op==Op::list);
    feed("9 BO",O::pending); CHECK(f.in_progress()); f.discard_until_lf();
    feed("10 RESET 1\n",O::invalid); CHECK(!f.in_progress());
    feed("11 PING\n",O::command); CHECK(c.id==11);
    f.discard_until_lf(); feed("12 LIST\n",O::command); CHECK(c.id==12);
    feed("13 PING\r",O::pending); f.discard_until_lf(); feed("\n",O::invalid);
    feed("14 HELLO\n",O::command); CHECK(c.id==14);
    std::cout << "PASS: fragmented, CRLF, malformed, oversize, binary, suffix discard, recovery\n";
}
