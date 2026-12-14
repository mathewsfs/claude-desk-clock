#include "boot_policy.h"

bool reset_was_crash(uint32_t reason) {
    return reason == 1 || reason == 2 || reason == 3;  // WDT, EXCEPTION, SOFT_WDT
}
