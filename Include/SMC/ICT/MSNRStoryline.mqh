// MSNR Storyline combines a closed higher-timeframe rejection and a later
// primary-timeframe structure break. No terminal reads occur during replay.
#ifndef __SMC_MSNR_STORYLINE_MQH__
#define __SMC_MSNR_STORYLINE_MQH__

#include "MSNR.mqh"

bool SmcMSNRRejects(const SmcRecord &level,const MqlRates &bar)
  {
   if(!SmcMSNRTouch(level,bar)) return false;
   if(level.direction > 0) return MathMin(bar.open,bar.close) > level.upper;
   return MathMax(bar.open,bar.close) < level.lower;
  }

#endif
