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

// Track the latest opposing primary pivot, including breaks before the
// rejection. Never reuse an old break or confirm on the rejection close.
bool SmcMSNRConfirmation(const MqlRates &rates[],const SmcSnapshot &snapshot,
                         const double tick,SmcRecord &story)
  {
   SmcRecord pivot;
   int formed = -1;
   int first = 1;
   while(first < ArraySize(rates) && rates[first].time < story.confirmedAt) first++;
   // An earlier pivot would already have expired at the first eligible break.
   first = MathMax(1,first-snapshot.config.maxZoneAge);
   for(int i = first; i < ArraySize(rates); i++)
     {
      if(formed >= 0 && i-formed > snapshot.config.maxZoneAge) formed = -1;
      if(formed >= 0 && SmcMSNRBreak(pivot,rates[i].close,tick))
        {
         if(rates[i].time >= story.confirmedAt)
           {
            story.state = "CONFIRMED";
            story.secondaryId = pivot.id;
            story.referencePrice = story.direction > 0 ? pivot.upper : pivot.lower;
            story.comparisonPrice = rates[i].close;
            story.updatedAt = SmcBarClosedAt(rates[i].time,snapshot.timeframe);
            return true;
           }
         formed = -1;
        }
      ENUM_SMC_CONCEPT shape;
      int direction;
      if(SmcMSNRPair(rates[i-1],rates[i],shape,direction) && shape != MSNR_GAP &&
         direction == -story.direction)
        {
         SmcMSNRLevel(rates[i-1],rates[i],snapshot.symbol,snapshot.timeframe,pivot);
         formed = i;
        }
     }
   return false;
  }

bool SmcBuildMSNRStory(const MqlRates &rates[],const MqlRates &higher[],const int count,
                       const SmcSnapshot &snapshot,const double tick,SmcRecord &story)
  {
   SmcRecord parent;
   int rejection;
   if(!SmcMSNRRejection(higher,count,snapshot,tick,parent,rejection) ||
      SmcMSNRInvalidated(higher,count,rejection,parent,tick)) return false;
   story.Init();
   story.concept = MSNR_STORYLINE;
   story.direction = parent.direction;
   story.sourceTime = higher[rejection].time;
   story.confirmedAt = SmcBarClosedAt(story.sourceTime,snapshot.config.msnrHigherTimeframe);
   if(story.confirmedAt < rates[0].time) return false;
   story.updatedAt = story.confirmedAt;
   story.lower = parent.lower;
   story.upper = parent.upper;
   story.relatedId = parent.id;
   story.id = SmcRecordId(story.concept,snapshot.symbol,snapshot.timeframe,story.sourceTime,
                          story.direction,parent.id);
   story.state = "PENDING";
   SmcMSNRConfirmation(rates,snapshot,tick,story);
   return true;
  }

void SmcDetectMSNRStoryline(const MqlRates &rates[],const MqlRates &higher[],
                            SmcSnapshot &snapshot,const double tick)
  {
   SmcClearPatternRecords(snapshot,MSNR_STORYLINE);
   if(!snapshot.config.HasStoryline())
     {
      SmcSetModuleStatus(snapshot,MSNR_STORYLINE,SMC_STATUS_DISABLED,0,false,"Disabled by configuration");
      return;
     }
   ENUM_TIMEFRAMES tf = snapshot.config.msnrHigherTimeframe;
   int count = 0;
   int total = ArraySize(higher);
   while(count < total && SmcBarClosedAt(higher[count].time,tf) <= snapshot.asOf)
      count++;
   // Ignore future prices, but a forming candle must not hide older closed bars.
   bool ordered = true;
   for(int i = count+1; i < total; i++)
      if(higher[i].time <= higher[i-1].time) { ordered = false; break; }
   if(!ordered || !SmcValidBars(higher,count))
     {
      SmcSetModuleStatus(snapshot,MSNR_STORYLINE,SMC_STATUS_ERROR,0,false,"Invalid MSNR higher history");
      return;
     }
   if(count < 3 || ArraySize(rates) < 2)
     {
      SmcSetModuleStatus(snapshot,MSNR_STORYLINE,SMC_STATUS_NOT_READY,0,false,"Insufficient MSNR history");
      return;
     }
   SmcRecord story;
   if(SmcBuildMSNRStory(rates,higher,count,snapshot,tick,story) && !SmcAppendRecord(snapshot,story))
     {
      SmcSetModuleStatus(snapshot,MSNR_STORYLINE,SMC_STATUS_ERROR,0,false,"Cannot store MSNR Storyline");
      return;
     }
   SmcSetModuleStatus(snapshot,MSNR_STORYLINE,SMC_STATUS_READY,snapshot.asOf);
  }

#endif
