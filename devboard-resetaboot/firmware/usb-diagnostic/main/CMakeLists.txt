idf_component_register(SRCS "main.cpp"
    INCLUDE_DIRS "../../core"
    REQUIRES esp_driver_usb_serial_jtag esp_timer esp_hw_support esp_app_format)
target_compile_features(${COMPONENT_LIB} PRIVATE cxx_std_17)
