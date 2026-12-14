#include "trig.h"

float sin_deg(float deg) {
    while (deg < 0)
        deg += 360;
    while (deg >= 360)
        deg -= 360;
    float sign = 1;
    if (deg >= 180) {
        deg -= 180;
        sign = -1;
    }
    float p = deg * (180 - deg);
    return sign * 4 * p / (40500 - p);
}

float cos_deg(float deg) {
    return sin_deg(deg + 90);
}
