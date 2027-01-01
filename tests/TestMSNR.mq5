#property strict
#include "SnapshotFixture.mqh"
#include <SMC/Utils/SnapshotExporter.mqh>
#include "TestHarness.mqh"
#include <SMC/Core/IctEngine.mqh>

void MSNRBar(MqlRates &bar,const int minute,const double start,const double finish,
             const double low,const double high)
  {
   ZeroMemory(bar);
   bar.time = D'2026.01.05 00:00' + minute*60;
   bar.open = start;
   bar.close = finish;
   bar.low = low;
   bar.high = high;
  }

// Send an actual multi-timeframe replay to the schema and reader checks.
void ExportMSNRFixture()
  {
   SmcConfig config;
   config.SetDefaults();
   config.msnrHigherTimeframe = PERIOD_M5;
   config.enableCalendar = false;
   config.enablePO3 = false;
   config.enableDisplacement = false;
   config.enableMSS = false;
   config.enableBPR = false;
   config.enableIFVG = false;
   config.maxRecordsPerConcept = 1;
   MqlRates primary[],higher[],empty[];
   int n = config.lookbackBars+config.WarmupBars();
   ArrayResize(primary,n);
   for(int i = 0; i < n; i++) MSNRBar(primary[i],i-n+16,108,108,108,108);
   MSNRBar(primary[n-12],4,108,100,99,109);
   MSNRBar(primary[n-11],5,100,102,99,102);
   for(int i = 6; i < 9; i++) MSNRBar(primary[n-16+i],i,102,102,102,102);
   MSNRBar(primary[n-7],9,102,104,102,105);
   MSNRBar(primary[n-6],10,104,103,103,106);
   MSNRBar(primary[n-5],11,103,101,100,103);
   MSNRBar(primary[n-4],12,101,102,101,102);
   MSNRBar(primary[n-3],13,102,105,102,105);
   MSNRBar(primary[n-2],14,105,103,102,105);
   MSNRBar(primary[n-1],15,103,106,102,107);
   ArrayResize(higher,3);
   MSNRBar(higher[0],0,108,100,99,109);
   MSNRBar(higher[1],5,100,104,99,105);
   MSNRBar(higher[2],10,104,103,100,106);

   SmcSnapshot snapshot;
   TestAssert(SmcEvaluateWithHigher(primary,empty,empty,empty,empty,higher,config,
                                   "TEST",PERIOD_M1,0.01,0.1,0.01,snapshot),"multi-timeframe replay ready");
   SmcRecord story;
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.state == "CONFIRMED",
              "per-concept limits preserve the confirmed story");
   string json = CSmcSnapshotExporter::ToJSON(snapshot);
   string filename = "SMC_Tests\\msnr-"+SMC_TestRunId+".json";
   TestAssert(CSmcSnapshotExporter::Export(snapshot,filename),"export Storyline");
   TestAssert(SaveDetectedSnapshotFixture(filename,json),"preserve exact MSNR bytes for readers");
   TestAssert(FileDelete(filename,FILE_COMMON),"remove test export");
  }

void OnStart()
  {
   TestBegin("snapshot_export");
   MqlRates up,down,bar;
   MSNRBar(up,0,100,105,98,108);
   MSNRBar(down,1,105,101,99,109);
   SmcRecord level;
   TestAssert(SmcMSNRLevel(up,down,"TEST",PERIOD_M1,level),"A resistance detected");
   TestAssert(level.concept == MSNR_A && level.direction == -1,"A starts as resistance");
   TestAssert(level.lower == 105 && level.upper == 105,"A ignores both wick extremes");
   TestAssert(level.sourceTime == up.time && level.confirmedAt == down.time+60,
              "two closed candles required");
   TestAssert(level.updatedAt == level.confirmedAt && level.state == "FRESH",
              "formation does not count as a retest");

   string initialID = level.id;
   MSNRBar(bar,2,103,105,102,105);
   SmcAdvanceMSNR(level,bar,bar.time+60,0.01);
   TestAssert(level.state == "TESTED" && level.direction == -1,"exact close is contact only");
   MSNRBar(bar,3,104,105.005,103,106);
   SmcAdvanceMSNR(level,bar,bar.time+60,0.01);
   TestAssert(level.state == "TESTED" && level.updatedAt == bar.time,"sub-tick move keeps first touch");
   MSNRBar(bar,4,104,105.01,103,106);
   SmcAdvanceMSNR(level,bar,bar.time+60,0.01);
   TestAssert(level.state == "RBS" && level.direction == 1,"one tick flips to support");
   TestAssert(level.id == initialID && level.updatedAt == bar.time+60,"flip preserves identity");
   MSNRBar(bar,5,106,107,105,108);
   SmcAdvanceMSNR(level,bar,bar.time+60,0.01);
   TestAssert(level.state == "RBS_RETEST","wick retests flipped support");
   MSNRBar(bar,6,106,104,103,108);
   SmcAdvanceMSNR(level,bar,bar.time+60,0.01);
   TestAssert(level.state == "SBR" && level.id == initialID,"second flip restores resistance");
   MSNRBar(bar,7,104,103,102,105);
   SmcAdvanceMSNR(level,bar,bar.time+60,0.01);
   TestAssert(level.state == "SBR_RETEST" && level.direction == -1,"SBR retest");

   MSNRBar(bar,2,102,104,99,107);
   TestAssert(SmcMSNRLevel(down,bar,"TEST",PERIOD_M1,level),"V support detected");
   TestAssert(level.concept == MSNR_V && level.direction == 1,"V starts as support");
   TestAssert(level.lower == 101 && level.upper == 102,"unequal junction preserves both prices");
   TestAssert(!SmcMSNRBreak(level,101.5,0.01) && SmcMSNRBreak(level,100.99,0.01),
              "support break must clear the far edge");
   TestAssert(SmcMSNRLevel(up,bar,"TEST",PERIOD_M1,level) &&
              level.concept == MSNR_GAP && level.direction == 1,"bullish GAP");
   MSNRBar(bar,2,101,99,98,102);
   TestAssert(SmcMSNRLevel(down,bar,"TEST",PERIOD_M1,level) &&
              level.concept == MSNR_GAP && level.direction == -1,"bearish GAP without a price jump");
   MSNRBar(bar,2,101,101,99,104);
   TestAssert(!SmcMSNRLevel(down,bar,"TEST",PERIOD_M1,level),"second body cannot be a doji");
   TestAssert(!SmcMSNRLevel(bar,up,"TEST",PERIOD_M1,level),"first body cannot be a doji");

   MqlRates rates[];
   ArrayResize(rates,4);
   rates[0] = up;
   rates[1] = down;
   MSNRBar(rates[2],2,101,103,100,104);
   MSNRBar(rates[3],3,103,104,102,105);
   SmcSnapshot snapshot;
   snapshot.Reset();
   snapshot.symbol = "TEST";
   snapshot.timeframe = PERIOD_M1;
   snapshot.asOf = rates[3].time+60;
   snapshot.config.enableMSNR = true;
   snapshot.config.maxZoneAge = 2;
   SmcDetectMSNRLevels(rates,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_A,level) && level.state == "TESTED","age boundary included");
   TestAssert(snapshot.IsReady(MSNR_GAP) && ArraySize(snapshot.records) == 3,"one record per pair");
   snapshot.config.maxZoneAge = 1;
   SmcDetectMSNRLevels(rates,snapshot,0.01);
   TestAssert(!snapshot.Latest(MSNR_A,level) && ArraySize(snapshot.records) == 2,
              "older levels expire without duplicating retained records");
   ArrayResize(rates,1);
   SmcDetectMSNRLevels(rates,snapshot,0.01);
   TestAssert(!snapshot.IsReady(MSNR_V) && ArraySize(snapshot.records) == 0,"short history clears levels");

   MqlRates higher[];
   ArrayResize(higher,3);
   MSNRBar(higher[0],0,108,100,99,109);
   MSNRBar(higher[1],5,100,104,99,105);
   MSNRBar(higher[2],10,104,103,100,106);
   ArrayResize(rates,3);
   MSNRBar(rates[0],13,102,105,102,105);
   MSNRBar(rates[1],14,105,103,102,105);
   MSNRBar(rates[2],15,103,106,102,107);
   snapshot.config.msnrHigherTimeframe = PERIOD_M5;
   snapshot.config.maxZoneAge = 20;
   snapshot.asOf = rates[2].time+60;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   SmcRecord story;
   TestAssert(snapshot.IsReady(MSNR_STORYLINE) && snapshot.Latest(MSNR_STORYLINE,story),
              "higher support rejection creates a story");
   TestAssert(story.state == "CONFIRMED" && story.direction == 1,"later A break confirms bullish story");
   TestAssert(story.referencePrice == 105 && story.comparisonPrice == 106,"break prices retained");
   TestAssert(story.relatedId == SmcRecordId(MSNR_V,"TEST",PERIOD_M5,higher[0].time,1),
              "story references higher V");
   TestAssert(story.secondaryId == SmcRecordId(MSNR_A,"TEST",PERIOD_M1,rates[0].time,-1),
              "story references primary A");
   TestAssert(story.confirmedAt == rates[2].time && story.updatedAt == snapshot.asOf,
              "rejection and later breakout have distinct timestamps");
   string storyID = story.id;
   ArrayResize(rates,2);
   snapshot.asOf = rates[1].time+60;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.state == "PENDING" &&
              story.id == storyID && story.secondaryId == "","prefix remains pending under same ID");
   ArrayResize(rates,3);
   MSNRBar(rates[0],12,102,105,102,105);
   MSNRBar(rates[1],13,105,103,102,105);
   MSNRBar(rates[2],14,103,106,102,107);
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.state == "PENDING",
              "break on the rejection candle close is too early");
   ArrayResize(rates,4);
   MSNRBar(rates[3],15,106,107,105,108);
   snapshot.asOf = rates[3].time+60;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.state == "PENDING",
              "the previously broken A cannot confirm again");
   ArrayResize(higher,4);
   MSNRBar(higher[3],15,103,98,97,103);
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.id == storyID,
              "forming higher close cannot invalidate a story");
   snapshot.asOf = higher[3].time+300;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.IsReady(MSNR_STORYLINE) && !snapshot.Latest(MSNR_STORYLINE,story),
              "closed higher break removes the current story");
   higher[3].high = 104;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.direction == -1 && story.id != storyID,
              "new higher resistance rejection replaces the invalidated bullish story");
   MSNRBar(higher[2],10,104,100,99,106);
   snapshot.asOf = rates[3].time+60;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(!snapshot.Latest(MSNR_STORYLINE,story),"a body on support consumes freshness without rejection");

   ArrayResize(higher,3);
   MSNRBar(higher[0],0,100,110,99,112);
   MSNRBar(higher[1],5,110,106,105,111);
   MSNRBar(higher[2],10,106,107,104,110);
   ArrayResize(rates,3);
   MSNRBar(rates[0],13,108,105,105,109);
   MSNRBar(rates[1],14,105,107,105,108);
   MSNRBar(rates[2],15,107,104,103,108);
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.Latest(MSNR_STORYLINE,story) && story.state == "CONFIRMED" &&
              story.direction == -1 && story.lower == 110,"higher A plus lower V break is bearish");
   higher[1].time = higher[0].time;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   int index = snapshot.ModuleIndex(MSNR_STORYLINE);
   TestAssert(index >= 0 && snapshot.modules[index].status == SMC_STATUS_ERROR &&
              !snapshot.Latest(MSNR_STORYLINE,story),"unordered history removes prior confirmation");

   // The middle two bodies form resistance at 110 above fresh support at 100.
   ArrayResize(higher,4);
   MSNRBar(higher[0],0,108,100,99,108);
   MSNRBar(higher[1],5,100,110,100,111);
   MSNRBar(higher[2],10,110,105,104,111);
   MSNRBar(higher[3],15,105,106,100,110);
   snapshot.asOf = higher[3].time+300;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(snapshot.IsReady(MSNR_STORYLINE) && !snapshot.Latest(MSNR_STORYLINE,story),
              "opposing fresh rejections on one candle do not imply a direction");

   higher[1].time = snapshot.asOf;
   SmcDetectMSNRStoryline(rates,higher,snapshot,0.01);
   TestAssert(index >= 0 && snapshot.modules[index].status == SMC_STATUS_ERROR,
              "out-of-order future timestamp cannot mask valid closed candles");

   ExportMSNRFixture();
   TestFinish();
  }
