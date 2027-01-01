// Shared predicates for chronological broker candles.
#ifndef __SMC_CLOSED_BARS_MQH__
#define __SMC_CLOSED_BARS_MQH__

bool SmcValidBars(const MqlRates &rates[],const int limit = -1)
  {
   if(ArrayGetAsSeries(rates)) return false;
   int count = limit < 0 ? ArraySize(rates) : limit;
   if(count > ArraySize(rates)) return false;
   for(int i = 0; i < count; i++)
     {
      if(rates[i].time <= 0 || (i > 0 && rates[i].time <= rates[i-1].time) ||
         !MathIsValidNumber(rates[i].open) || !MathIsValidNumber(rates[i].high) ||
         !MathIsValidNumber(rates[i].low) || !MathIsValidNumber(rates[i].close) ||
         rates[i].high < MathMax(rates[i].open, rates[i].close) ||
         rates[i].low > MathMin(rates[i].open, rates[i].close) || rates[i].low > rates[i].high)
         return false;
     }
   return true;
  }

// Call only once the entire right-hand confirmation window has closed.
// Equal highs/lows do not create a swing.
bool SmcIsStrictSwing(const MqlRates &rates[], const int pivot,
                      const int strength, const bool highSide)
  {
   if(strength < 1 || pivot < strength || pivot + strength >= ArraySize(rates))
      return false;
   for(int offset = 1; offset <= strength; offset++)
     {
      if(highSide && (rates[pivot].high <= rates[pivot-offset].high ||
                     rates[pivot].high <= rates[pivot+offset].high)) return false;
      if(!highSide && (rates[pivot].low >= rates[pivot-offset].low ||
                      rates[pivot].low >= rates[pivot+offset].low)) return false;
     }
   return true;
  }

#endif
