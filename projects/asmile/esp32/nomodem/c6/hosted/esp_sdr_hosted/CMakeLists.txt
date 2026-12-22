# esp-sdr (ESPARGOS, GPL-3.0, commit fissato in prepara_c6_lte.sh) dentro esp_hosted sul C6 della JC. 22/12/2026.
# I sorgenti si prendono dal clone di esp-sdr ($SDR_DIR, default ~/esp/esp-sdr); genera.py li adatta.
if(DEFINED ENV{SDR_DIR})
    set(sdr "$ENV{SDR_DIR}/main")
else()
    set(sdr "$ENV{HOME}/esp/esp-sdr/main")
endif()
set(gen "${CMAKE_CURRENT_BINARY_DIR}/gen")
idf_build_get_property(python PYTHON)
execute_process(COMMAND "${python}" "${CMAKE_CURRENT_LIST_DIR}/genera.py" "${sdr}" "${gen}" RESULT_VARIABLE esito)
if(NOT esito EQUAL 0)
    message(FATAL_ERROR "genera.py fallito: sorgenti di esp-sdr non al commit atteso?")
endif()

# C6_VARIANTE=normale (default): solo LTE_MODO, niente esp-sdr. C6_VARIANTE=lte: esp-sdr + blocco riservato.
if("$ENV{C6_VARIANTE}" STREQUAL "lte")
    idf_component_register(
        SRCS "${gen}/receiver_hosted.c" "sdr_hosted.c" "modo_lte.c"
             "${sdr}/common/burst_version.c" "${sdr}/common/rx_recalibration.c" "${sdr}/common/rx_calibration_state.c"
        INCLUDE_DIRS "."
        PRIV_INCLUDE_DIRS "${gen}" "${sdr}/common" "${sdr}/diagnostics"
        REQUIRES esp_hw_support esp_phy esp_wifi esp_timer nvs_flash esp_driver_gpio esp_driver_uart
                 esp_driver_usb_serial_jtag heap esp_rom app_update esp_app_format)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE ESP_SDR_HOSTED_LTE=1)
    target_link_options(${COMPONENT_LIB} INTERFACE "-T${gen}/sram_guard.ld")
    target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=chip_v7_set_chan_ana")
    target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=set_rx_gain_cal_dc_new")
else()
    idf_component_register(SRCS "modo_lte.c" INCLUDE_DIRS "." REQUIRES app_update esp_app_format)
endif()
