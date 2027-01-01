先在本专家根目录执行 python3 -B build_local.py 生成忽略的开发包，再执行 python3 -B tests/verify.py 等五组回归。历史版本文件冻结不修改；本测试目录基于 v2.3.10，后续按新候选同步版本断言。真实数据不得进入测试。
