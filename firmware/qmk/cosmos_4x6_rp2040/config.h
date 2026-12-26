// Provisional QMK configuration for handwired 4x6+4 split (2x RP2040-Zero).
// Uses ONLY the two long edges (GP0-GP8, GP14-GP15, GP26); rear row GP9-GP13 untouched.
#pragma once

// Half-duplex single-wire PIO UART on GP0 (requires 5V, GND, GP0 between halves)
#define SERIAL_USART_TX_PIN GP0
#define SERIAL_PIO_USE_PIO0

// Flash left with -bl uf2-split-left and right with -bl uf2-split-right (EE_HANDS)
#define EE_HANDS

// Debounce (ms) for handwired MX switches
#define DEBOUNCE 5
