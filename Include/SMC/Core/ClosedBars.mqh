// Shared predicates for chronological broker candles.
#ifndef __SMC_CLOSED_BARS_MQH__
#define __SMC_CLOSED_BARS_MQH__

bool SmcValidBars(const MqlRates &rates[])
  {
   if(ArrayGetAsSeries(rates)) return false;
   for(int i = 0; i < ArraySize(rates); i++)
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

#endif
