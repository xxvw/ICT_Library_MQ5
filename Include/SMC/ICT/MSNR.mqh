// Malaysian support and resistance from chronological closed candle bodies.
#ifndef __SMC_MSNR_MQH__
#define __SMC_MSNR_MQH__

#include "../Core/SmcSnapshot.mqh"
#include "../Core/ClosedBars.mqh"

int SmcBodyDirection(const MqlRates &bar)
  {
   if(bar.close == bar.open) return 0;
   return bar.close > bar.open ? 1 : -1;
  }

// The second body determines the initial role. A doji interrupts the pair.
bool SmcMSNRPair(const MqlRates &first,const MqlRates &second,
                 ENUM_SMC_CONCEPT &shape,int &direction)
  {
   int previous = SmcBodyDirection(first);
   direction = SmcBodyDirection(second);
   if(previous == 0 || direction == 0) return false;
   if(previous == direction) shape = MSNR_GAP;
   else shape = direction > 0 ? MSNR_V : MSNR_A;
   return true;
  }

#endif
