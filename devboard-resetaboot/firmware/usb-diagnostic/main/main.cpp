// USB-only commissioning image. Deliberately NO GPIO configuration or writes.
#include "framer.hpp"
#include "driver/usb_serial_jtag.h"
#include "esp_app_desc.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <cstdio>

using namespace resetaboot;
namespace {
constexpr char profile[] = "c3-supermini-usb-only";
char identity[13]{};
char session[17]{};
char build[65]{};
constexpr std::uint32_t max_wait_ms = 20;

void hex(const std::uint8_t* src, std::size_t n, char* dest) {
    constexpr char digits[] = "0123456789abcdef";
    for (std::size_t i=0;i<n;++i) {
        dest[2*i]=digits[src[i]>>4]; dest[2*i+1]=digits[src[i]&15];
    }
    dest[n*2]='\0';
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
bool respond(std::uint32_t id, std::uint8_t channel, const char* result, std::uint32_t high) {
    char line[512];
    const int n=std::snprintf(line,sizeof line,
        "{\"v\":1,\"supervisor\":\"%s\",\"session\":\"%s\",\"build\":\"%s\","
        "\"profile\":\"%s\",\"id\":%lu,\"channel\":%u,\"result\":\"%s\","
        "\"terminal\":true,\"evidence\":\"NONE\",\"high_water\":%lu,"
        "\"enabled_mask\":0,\"active_id\":0,\"gpio_control\":false,"
        "\"reset_asserted\":false,\"boot_asserted\":false}\n",
        identity,session,build,profile,static_cast<unsigned long>(id),static_cast<unsigned>(channel),
        result,static_cast<unsigned long>(high));
    if(n<=0 || static_cast<std::size_t>(n)>=sizeof line) return false;
    const auto written=usb_serial_jtag_write_bytes(line,static_cast<std::size_t>(n),pdMS_TO_TICKS(max_wait_ms));
    return written==n; // A partial response is not retried; host rejects incomplete/ambiguous receipt.
}
}

extern "C" void app_main() {
    std::uint8_t mac[6]{}, nonce[8]{};
    if(esp_efuse_mac_get_default(mac)!=ESP_OK) return;
    esp_fill_random(nonce,sizeof nonce); // boot-instance discriminator, not authentication
    hex(mac,sizeof mac,identity); hex(nonce,sizeof nonce,session);
    hex(esp_app_get_description()->app_elf_sha256,32,build);
    usb_serial_jtag_driver_config_t config{};
    config.tx_buffer_size=1024; config.rx_buffer_size=1024;
    if(usb_serial_jtag_driver_install(&config)!=ESP_OK) return;
    Framer framing;
    Sequencer model; // immutable zero mask; hardware actuation is entirely absent.
    std::uint8_t bytes[64]{};
    std::int64_t last_byte_us = esp_timer_get_time();
    for(;;) {
        const int count=usb_serial_jtag_read_bytes(bytes,sizeof bytes,pdMS_TO_TICKS(max_wait_ms));
        const auto received_us = esp_timer_get_time();
        // An idle partial frame is poisoned, not reset to an executable suffix.
        if (received_us - last_byte_us >= 1000000) framing.discard_until_lf();
        if (count > 0) last_byte_us = received_us;
        for(int i=0;i<count;++i) {
            Command cmd{};
            auto outcome=framing.push(bytes[i],cmd);
            if(outcome==Framer::Outcome::pending) continue;
            Event unused{};
            const auto now=static_cast<std::uint64_t>(esp_timer_get_time()/1000);
            model.tick(now,unused);
            if(outcome==Framer::Outcome::invalid) {
                if(!respond(0,0,"INVALID_FRAME",model.high_water())) framing.reset();
            } else {
                const auto event=model.submit(cmd,now);
                if(!respond(event.id,event.channel,name(event.result),model.high_water())) framing.reset();
            }
        }
        if(count<=0) vTaskDelay(1);
    }
}
