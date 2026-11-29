idf_component_register(SRCS "../../driver-common/c3_main.cpp"
    INCLUDE_DIRS "../../core" "../../driver-common"
    REQUIRES esp_driver_gpio esp_driver_usb_serial_jtag esp_timer esp_hw_support esp_app_format esp_system)
target_compile_features(${COMPONENT_LIB} PRIVATE cxx_std_17)
target_compile_definitions(${COMPONENT_LIB} PRIVATE RAB_FIXTURE)
option(RESETABOOT_FIXTURE_ENABLE "Enable disconnected-driver pulse fixture (never attach target)" OFF)
if(RESETABOOT_FIXTURE_ENABLE)
  target_compile_definitions(${COMPONENT_LIB} PRIVATE RAB_FIXTURE_ENABLED)
endif()
