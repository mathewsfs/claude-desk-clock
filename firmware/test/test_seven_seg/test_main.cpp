#include <unity.h>

#include "seven_seg.h"

void setUp() {}
void tearDown() {}

// bits: a=1 (topo), b=2, c=4, d=8 (base), e=16, f=32, g=64 (meio)
static void digitos() {
    TEST_ASSERT_EQUAL_HEX8(0x3F, seg_mask(0));
    TEST_ASSERT_EQUAL_HEX8(0x06, seg_mask(1));
    TEST_ASSERT_EQUAL_HEX8(0x07, seg_mask(7));
    TEST_ASSERT_EQUAL_HEX8(0x7F, seg_mask(8));
    TEST_ASSERT_EQUAL_HEX8(0x00, seg_mask(10));
    TEST_ASSERT_EQUAL_HEX8(0x00, seg_mask(-1));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(digitos);
    return UNITY_END();
}
