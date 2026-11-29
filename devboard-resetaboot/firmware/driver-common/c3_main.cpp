// New adapter only. The USB-only diagnostic source remains independent.
#include "controller.hpp"
#include "gates.hpp"
#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "esp_app_desc.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "esp_task_wdt.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <cstdio>

using namespace resetaboot;
using namespace resetaboot::driver;
namespace {
#if defined(RAB_FIXTURE)
constexpr Profile mode=Profile::fixture;
#if defined(RAB_FIXTURE_ENABLED)
constexpr bool enabled=true;
constexpr char profile[]="c3-supermini-driver-fixture";
#else
constexpr bool enabled=false;
constexpr char profile[]="c3-supermini-driver-fixture-disabled";
#endif
#elif defined(RAB_SUPERVISOR)
constexpr Profile mode=Profile::supervisor;
// Deliberately no enabled target build path until later owner-authorized profile review.
constexpr bool enabled=false;
constexpr char profile[]="c3-supermini-supervisor-disabled";
#else
#error Explicit project profile required
#endif
constexpr gpio_num_t pin(Gate g) { return g==Gate::en ? GPIO_NUM_0 : GPIO_NUM_1; }
struct Pins {
    bool level(Gate g,bool high) { return gpio_set_level(pin(g),high?1:0)==ESP_OK; }
    bool enable(Gate g) {
        gpio_config_t c{};
        c.pin_bit_mask=1ULL<<static_cast<unsigned>(pin(g));
        c.mode=GPIO_MODE_OUTPUT;
        c.pull_up_en=GPIO_PULLUP_DISABLE;
        c.pull_down_en=GPIO_PULLDOWN_DISABLE;
        c.intr_type=GPIO_INTR_DISABLE;
        return gpio_config(&c)==ESP_OK;
    }
    void disable(Gate g) { (void)gpio_set_direction(pin(g),GPIO_MODE_DISABLE); }
};
void hex(const std::uint8_t* src,std::size_t n,char* out) {
    constexpr char digits[]="0123456789abcdef";
    for(std::size_t i=0;i<n;++i) { out[2*i]=digits[src[i]>>4]; out[2*i+1]=digits[src[i]&15]; }
    out[n*2]='\0';
}
const char* name(Result r) {
    switch(r) {
        case Result::ok:return "OK"; case Result::started:return "STARTED";
        case Result::complete:return "COMPLETE"; case Result::released:return "RELEASED";
        case Result::aborted:return "ABORTED"; case Result::disabled:return "DISABLED";
        case Result::busy:return "BUSY"; case Result::stale:return "STALE";
        case Result::invalid:return "INVALID"; case Result::clock_fault:return "CLOCK_FAULT";
    }
    return "INVALID";
}
struct IO {
    Pins pins;
    Gates<Pins> gates{pins,enabled};
    char identity[13]{},session[17]{},build[65]{};
    bool apply(Lines l) { return gates.apply(l); }
    void stop() { gates.stop(); }
    void new_ticket(char (&out)[17]) {
        std::uint8_t bytes[8]{};
        esp_fill_random(bytes,sizeof bytes); hex(bytes,sizeof bytes,out);
    }
    bool send(const Receipt& r) {
        char buf[640];
        auto yes=[](bool x){return x?"true":"false";};
        int n=std::snprintf(buf,sizeof buf,
            "{\"v\":2,\"supervisor\":\"%s\",\"session\":\"%s\",\"build\":\"%s\","
            "\"profile\":\"%s\",\"ticket\":\"%s\",\"id\":%lu,\"channel\":%u,"
            "\"result\":\"%s\",\"terminal\":%s,\"evidence\":\"%s\","
            "\"high_water\":%lu,\"enabled_mask\":%u,\"active_id\":%lu,"
            "\"gpio_control\":%s,\"target_authorized\":false,"
            "\"reset_asserted\":%s,\"boot_asserted\":%s}\n",
            identity,session,build,profile,r.ticket,static_cast<unsigned long>(r.event.id),
            static_cast<unsigned>(r.event.channel),r.override_result?r.override_result:name(r.event.result),
            yes(r.terminal),r.event.result==Result::complete?"COMMAND_ACK":"NONE",
            static_cast<unsigned long>(r.high),r.enabled?1u:0u,static_cast<unsigned long>(r.active),
            yes(r.enabled),yes(r.commanded.reset),yes(r.commanded.boot));
        if(n<=0 || static_cast<std::size_t>(n)>=sizeof buf) return false;
        return usb_serial_jtag_write_bytes(buf,static_cast<std::size_t>(n),0)==n;
    }
};
std::uint64_t now_ms() { return static_cast<std::uint64_t>(esp_timer_get_time()/1000); }
}
extern "C" void app_main() {
    IO io;
    if(!io.gates.init()) return;
    std::uint8_t mac[6]{},nonce[8]{};
    if(esp_efuse_mac_get_default(mac)!=ESP_OK) { io.stop(); return; }
    esp_fill_random(nonce,sizeof nonce);
    hex(mac,sizeof mac,io.identity); hex(nonce,sizeof nonce,io.session);
    hex(esp_app_get_description()->app_elf_sha256,32,io.build);
    usb_serial_jtag_driver_config_t c{};
    c.tx_buffer_size=2048; c.rx_buffer_size=1024;
    if(usb_serial_jtag_driver_install(&c)!=ESP_OK) { io.stop(); return; }
    if(esp_task_wdt_add(nullptr)!=ESP_OK) { io.stop(); return; }
    Controller<IO> ctl(io,mode,enabled);
    std::uint8_t bytes[32]{};
    for(;;) {
        ctl.tick(now_ms());
        if(!ctl.failed()) {
            const int n=usb_serial_jtag_read_bytes(bytes,sizeof bytes,0);
            if(n<0) ctl.transport_fault();
            else for(int i=0;i<n && !ctl.failed();++i) ctl.feed(bytes[i],now_ms());
        }
        if(esp_task_wdt_reset()!=ESP_OK) { ctl.transport_fault(); return; }
        vTaskDelay(1);
    }
}
