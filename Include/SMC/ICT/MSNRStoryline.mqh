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

// At most one candidate per higher close. Prefer the newest source on
// the same side. A candle rejecting both sides gives no directional evidence.
bool SmcMSNRRejection(const MqlRates &higher[],const int count,const SmcSnapshot &snapshot,
                      const double tick,SmcRecord &parent,int &rejection)
  {
   ENUM_TIMEFRAMES tf = snapshot.config.msnrHigherTimeframe;
   int first = MathMax(1,count-1-snapshot.config.maxZoneAge);
   rejection = -1;
   bool conflict = false;
   for(int i = first; i < count-1; i++)
     {
      SmcRecord level;
      if(!SmcMSNRLevel(higher[i-1],higher[i],snapshot.symbol,tf,level) || level.concept == MSNR_GAP)
         continue;
      for(int j = i+1; j < count; j++)
        {
         if(SmcMSNRBreak(level,higher[j].close,tick)) break;
         if(!SmcMSNRTouch(level,higher[j])) continue;
         if(j >= rejection && SmcMSNRRejects(level,higher[j]))
           {
            if(j > rejection) conflict = false;
            else if(parent.direction != level.direction) conflict = true;
            rejection = j;
            parent = level;
           }
         break; // A first contact consumes freshness even without rejection.
        }
     }
   return rejection >= 0 && !conflict;
  }

// A later higher close through the rejected zone cancels the setup and
// also invalidates an already confirmed direction.
bool SmcMSNRInvalidated(const MqlRates &higher[],const int count,const int rejection,
                        const SmcRecord &parent,const double tick)
  {
   for(int i = rejection+1; i < count; i++)
      if(SmcMSNRBreak(parent,higher[i].close,tick)) return true;
   return false;
  }

#endif
