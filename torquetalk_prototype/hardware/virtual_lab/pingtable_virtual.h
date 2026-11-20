// Feel ping table calibrated on the VIRTUAL Equa Lab (virtual_lab calibrate). Same procedure as the real rig.
#pragma once
#include "../firmware_esp32/TyreLab/gripping.h"
static const gp::PingTable PING_TABLE_VIRTUAL = {
  5, 6,
  {3.6f, 5.4f, 7.2f, 9.0f, 10.8f},
  {0.18f, 0.26f, 0.35f, 0.55f, 0.9f, 1.1f},
  {
    {1.5930f, 1.4077f, 1.2722f, 1.2721f, 1.2720f, 1.2719f},
    {1.6526f, 1.4166f, 1.2780f, 1.2544f, 1.2386f, 1.2318f},
    {1.6624f, 1.4138f, 1.2779f, 1.2260f, 1.2052f, 1.1996f},
    {1.6799f, 1.4173f, 1.3261f, 1.2561f, 1.2095f, 1.1998f},
    {1.6841f, 1.4166f, 1.3224f, 1.2393f, 1.2031f, 1.1837f},
  }
};
