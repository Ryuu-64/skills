---
name: unity-editor-profiling
description: Profile frame time, C# calls, memory allocations, retained objects, and Editor stalls in the Unity Editor on Windows.
---

- **To measure frame time**, use `Profiler (Standalone process)`, set the target to `Play Mode`, turn off `Deep Profile`, and inspect slow frames in `CPU Usage > Timeline`. [Unity Manual](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/standalone-process)
- **To trace C# calls**, briefly enable `Deep Profile`, then turn it off and measure again once you find the hotspot, because instrumentation adds CPU and memory overhead. [Unity Manual](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/deep-profiling)
- **To find what allocates memory**, enable `Call Stacks > GC.Alloc`, record another capture, and select an allocation sample to see its call stack. [Unity Manual](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/visualizing-data/cpu/navigating)
- **To find which objects have not been released**, use `Memory Profiler`, set the target to `Editor`, capture snapshots in the same game state before and after the operation, and use `Compare Snapshots` and `References` to find which objects are accumulating and what holds references to them. [Unity Manual](https://docs.unity3d.com/Packages/com.unity.memoryprofiler@1.1/manual/snapshots-comparison.html)
- **To investigate stalls in the Editor itself**, switch the Profiler target to `Edit` and expand `EditorLoop` to see the overhead from the Inspector, Editor scripts, and similar work. [Unity Manual](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/play-edit-samples)
