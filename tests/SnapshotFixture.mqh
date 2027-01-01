#ifndef SMC_SNAPSHOT_FIXTURE_MQH
#define SMC_SNAPSHOT_FIXTURE_MQH

// Preserve the exporter's actual FILE_COMMON bytes in this isolated terminal's
// sandbox for the host runner's schema validation and six-language readers.
bool SaveDetectedSnapshotFixture(const string commonFile, const string expected)
  {
   int source = FileOpen(commonFile, FILE_READ | FILE_BIN | FILE_COMMON);
   if(source == INVALID_HANDLE) return false;
   int size = (int)FileSize(source);
   uchar bytes[];
   ArrayResize(bytes, size);
   uint read = FileReadArray(source, bytes, 0, size);
   FileClose(source);
   if(size <= 0 || read != (uint)size ||
      CharArrayToString(bytes, 0, size, CP_UTF8) != expected) return false;
   int output = FileOpen("snapshot-fixture.json", FILE_WRITE | FILE_BIN);
   if(output == INVALID_HANDLE) return false;
   uint written = FileWriteArray(output, bytes, 0, size);
   FileFlush(output);
   FileClose(output);
   return written == (uint)size;
  }

#endif
