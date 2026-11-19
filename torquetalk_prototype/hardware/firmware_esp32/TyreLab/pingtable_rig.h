// GripPing ping table for the TyreLab rig — PLACEHOLDER VALUES, CALIBRATE ON YOUR RIG.
// Procedure (BUILD_GUIDE): for each surface (dry sandpaper, wet sandpaper, wet PTFE tape, soapy PTFE),
// measure mu with the pull test, run the drum at each speed below, send 'c' and record the printed R
// values (median of 10 pings). Rows = drum speeds (km/h of drum surface), columns = mu (ascending).
#pragma once
#include "gripping.h"
static const gp::PingTable PING_TABLE_RIG = {
  5, 6,
  {3.6f, 5.4f, 7.2f, 9.0f, 10.8f},                 // drum surface speed 1.0 ... 3.0 m/s
  {0.18f, 0.26f, 0.35f, 0.55f, 0.9f, 1.1f},
  {
    {1.60f, 1.16f, 1.04f, 0.94f, 0.85f, 0.85f},
    {1.62f, 1.17f, 1.04f, 0.94f, 0.85f, 0.85f},
    {1.64f, 1.18f, 1.05f, 0.94f, 0.85f, 0.85f},
    {1.66f, 1.19f, 1.05f, 0.94f, 0.85f, 0.85f},
    {1.68f, 1.20f, 1.06f, 0.95f, 0.85f, 0.85f},
  }
};
