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

bool SmcMSNRLevel(const MqlRates &first,const MqlRates &second,const string symbol,
                  const ENUM_TIMEFRAMES tf,SmcRecord &level)
  {
   level.Init();
   if(!SmcMSNRPair(first,second,level.concept,level.direction)) return false;
   level.sourceTime = first.time;
   level.confirmedAt = SmcBarClosedAt(second.time,tf);
   level.updatedAt = level.confirmedAt;
   level.referencePrice = first.close;
   level.comparisonPrice = second.open;
   level.lower = MathMin(first.close,second.open);
   level.upper = MathMax(first.close,second.open);
   level.id = SmcRecordId(level.concept,symbol,tf,first.time,level.direction);
   return true;
  }

// A strict break requires a close at least one tick past the far edge.
bool SmcMSNRBreak(const SmcRecord &level,const double close,const double tick)
  {
   double distance = level.direction > 0 ? level.lower-close : close-level.upper;
   return distance + tick*1e-8 >= tick;
  }

bool SmcMSNRTouch(const SmcRecord &level,const MqlRates &bar)
  {
   return bar.low <= level.upper && bar.high >= level.lower;
  }

void SmcAdvanceMSNR(SmcRecord &level,const MqlRates &bar,const datetime when,const double tick)
  {
   if(SmcMSNRBreak(level,bar.close,tick))
     {
      level.direction = -level.direction;
      level.state = level.direction > 0 ? "RBS" : "SBR";
     }
   else if(SmcMSNRTouch(level,bar))
     {
      if(level.state == "FRESH") level.state = "TESTED";
      else if(level.state == "RBS" || level.state == "SBR") level.state += "_RETEST";
      else return;
     }
   else return;
   level.updatedAt = when;
  }

void SmcMSNRLevelStatus(SmcSnapshot &snapshot,const ENUM_SMC_STATUS status,
                        const datetime asOf,const string message = "")
  {
   for(int i = MSNR_A; i <= MSNR_GAP; i++)
      SmcSetModuleStatus(snapshot,(ENUM_SMC_CONCEPT)i,status,asOf,false,message);
  }

void SmcClearMSNRLevels(SmcSnapshot &snapshot)
  {
   for(int i = MSNR_A; i <= MSNR_GAP; i++)
      SmcClearPatternRecords(snapshot,(ENUM_SMC_CONCEPT)i);
  }

#endif
