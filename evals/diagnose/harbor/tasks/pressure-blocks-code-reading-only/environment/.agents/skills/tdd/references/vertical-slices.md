# Vertical Slices

TDD 以垂直切片推进：一个测试，一个实现，再进入下一个测试。

## 水平切片反模式

不要先写所有测试，再写所有实现。那会把 RED 当成“写完测试列表”，把 GREEN 当成“补完所有代码”，测试容易变成猜测和实现细节清单。

```text
RED:   test1, test2, test3, test4, test5
GREEN: impl1, impl2, impl3, impl4, impl5
```

## 垂直切片协议

每个测试回应当前周期学到的内容。

```text
RED -> GREEN: test1 -> impl1
RED -> GREEN: test2 -> impl2
RED -> GREEN: test3 -> impl3
```

先用第一个行为做曳光弹，证明测试路径、公共接口和实现路径端到端可行。然后再扩展剩余行为。
