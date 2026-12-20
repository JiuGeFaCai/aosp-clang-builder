# 如何验证工具链

每次构建的结果以[工作流记录](https://github.com/JiuGeFaCai/aosp-clang-builder/actions/workflows/build.yml)为准。`BUILD_INFO.json` 记录对应的源码、工具版本和打包前检查。解压后的 GKI 测试在单独的任务中执行，需查看该任务的状态。

## 本地检查

```bash
python3 -m unittest discover -s tests -v
shellcheck scripts/install-rust.sh scripts/bindgen scripts/gki-check scripts/gki-make
actionlint
```

测试覆盖版本预设、补丁顺序与范围、工具查找、参数传递、符号链接、主机后端、libclang 和打包前置条件。

## 打包前

1. `verify` 检查主机 ELF 架构、动态依赖、glibc 符号需求、版本、压缩调试信息和目标文件。启用 AArch64 时额外进行 ThinLTO/KCFI 编译链接，启用 BPF 时检查 BPF 目标。
2. `relocation` 把工具链复制到含空格的新目录，保留相对链接。清空自定义搜索路径，验证内置头文件、compiler-rt、主机程序和默认 lld 的查找。启用 Rust 时还运行 `gki-check`。
3. `compatibility` 在原生 Ubuntu 24.04 容器中只读挂载工具链，执行 Clang、lld 和按所选配置启用的 KCFI、Rust 检查。
4. `package` 生成单目录 tar.xz、SHA-256 校验文件和构建记录。旧包重打包时只检查已有组件。

## 从最终压缩包验证 GKI

ARM64 主机、`r536225`、启用 Rust 且保留 ARM 后端时，工作流在另一台 Ubuntu 24.04 ARM64 主机下载产物并校验 SHA-256。内核固定在 [android16-6.12 的 105b5745](https://github.com/aosp-mirror/kernel_common/tree/105b5745f1d771060aa9fb7f75821f69bb2298fd)。可在安装好主机依赖后复现。

```bash
TC="$PWD/clang-r536225"
KERNEL="$HOME/android16-6.12/common"
OUT="$KERNEL/out"
env -i PATH=/usr/bin:/bin "$TC/bin/gki-check"
"$TC/bin/gki-make" -C "$KERNEL" O="$OUT" rustavailable
"$TC/bin/gki-make" -C "$KERNEL" O="$OUT" gki_defconfig
grep -qx 'CONFIG_RUST=y' "$OUT/.config"
"$TC/bin/gki-make" -C "$KERNEL" O="$OUT" -j4 prepare
test -s "$OUT/rust/bindings/bindings_generated.rs"
test -s "$OUT/rust/bindings.o"
test -s "$OUT/rust/kernel.o"
```

`gki-check` 使用[内核相同的版本探针](https://android.googlesource.com/kernel/common/+/refs/heads/android16-6.12/scripts/rust_is_available_bindgen_libclang.h)确认 bindgen 实际加载的 libclang 与 Clang 版本相同，并编译绑定。`prepare` 进一步检查内核头文件、Rust 的 core、宏和内核库。验证范围止于这些构建步骤，不包括完整 Image、设备启动、厂商模块加载或 KMI 一致性。
