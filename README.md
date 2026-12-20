# AOSP Clang Builder

在原生 Linux ARM64 或 x86_64 主机上，用 AOSP 指定的 LLVM 提交和补丁编译 Clang。默认构建 **Ubuntu ARM64 上用于 Android 6.12 GKI 的 `clang-r536225`**。整个目录可以移动，无需安装到 `/usr` 或手动指定 `LIBCLANG_PATH`。

## 下载后编译 GKI

在 [Actions](https://github.com/JiuGeFaCai/aosp-clang-builder/actions/workflows/build.yml) 中选择一次成功的 ARM64 构建，下载 `aosp-clang-r536225-ARM64`。解开 GitHub 的 ZIP，在包含 `.tar.xz` 的目录执行下面的命令。

```bash
sha256sum -c clang-r536225-linux-aarch64.tar.xz.sha256
tar -xf clang-r536225-linux-aarch64.tar.xz
TC="$PWD/clang-r536225"
"$TC/bin/clang" --version
"$TC/bin/gki-check"
```

在手机的 Ubuntu chroot 或 proot 内，请解压到支持执行权限和符号链接的 Linux 文件系统中。避免解到 `/sdcard` 或覆盖旧工具链目录。原生 Android shell 和 Termux 使用 Bionic，需要另一套主机构建。

`gki-check` 会实际运行 bindgen，比较它加载的 libclang 与 Clang 的版本，检查 Rust 源码，编译并链接一个使用生成绑定的 `no_std` Rust 目标文件。

编内核还需要 Ubuntu 的构建工具和开发库。Ubuntu 24.04 上可以先安装这些包。已有对应依赖时可跳过。

```bash
sudo apt-get update
sudo apt-get install -y build-essential bc bison flex libssl-dev libelf-dev libdw-dev \
  libcap-dev pahole pkg-config rsync cpio python3 zlib1g-dev libzstd-dev
```

在同一个终端把 `KERNEL` 改为包含 `Makefile` 和 `arch/arm64/configs/gki_defconfig` 的源码目录。建议使用独立的输出目录，避免复用不同版本的编译缓存。

```bash
KERNEL="$HOME/android16-6.12/common"
"$TC/bin/gki-make" -C "$KERNEL" O=out rustavailable
"$TC/bin/gki-make" -C "$KERNEL" O=out gki_defconfig
grep -x CONFIG_RUST=y "$KERNEL/out/.config"
"$TC/bin/gki-make" -C "$KERNEL" O=out -j4
```

`gki-make` 只给本次 make 设置工具路径和 Rust 源码路径，默认传入 `ARCH=arm64 LLVM=1 LLVM_IAS=1 RUSTC=rustc BINDGEN=bindgen`。可以在命令行继续传递 `O=`、`-j` 和内核目标。工具链本身会测试含空格路径，实际使用 Kbuild 时请使用不含空格的目录。

已有 Make 脚本也可以沿用。将新目录的 `bin` 放到 `PATH` 最前面即可。包内 `bindgen` 在自己的进程中指定同目录的 Clang 和 `../lib/libclang.so`。

```bash
export PATH="$TC/bin:$PATH"
make -C "$KERNEL" O=out ARCH=arm64 LLVM=1 rustavailable
```

## 包含哪些组件

| 目录或工具 | 用途 |
| --- | --- |
| `bin/clang`、`bin/clang++`、`bin/ld.lld` | 默认使用包内 lld，支持 zlib 和 zstd 调试信息压缩 |
| `bin/llvm-*`、`bin/llc`、`bin/opt` | 包括 Kbuild 和 Rust 使用的 llvm-ar、llvm-objcopy、llvm-readelf、llvm-link、llvm-as 等 |
| `lib/clang/` | Clang 内置头文件和主机架构的 compiler-rt builtins |
| `lib/libclang.so`、`include/clang-c/` | 与 Clang 从同一份 AOSP 补丁源码编译的共享库和 C API |
| `libexec/rust/` | 上游 Rust 1.82.0、主机标准库、rust-src、rustfmt 和 rustdoc，入口在 `bin/` |
| `bin/bindgen`、`libexec/bindgen` | 自动定位包内库的启动脚本和按 Cargo.lock 编译的 bindgen-cli 0.69.5 |
| `BUILD_INFO.json`、`AndroidVersion.txt`、`PATCHES.json` | 来源、提交、补丁、构建参数、版本和验证信息 |

该包针对普通 Make 构建。与 [Google Linux x86 预编译目录](https://android.googlesource.com/platform/prebuilts/clang/host/linux-x86/+/refs/heads/main/clang-r536225/) 相比，主机架构、优化配置、工具范围有差异。包中没有完整 Android sysroot、所有目标的运行库、Bazel/Kleaf 或 pahole。普通主机 C/C++ 程序使用 Ubuntu 提供的系统头文件和标准库。

默认 Rust 版本对应[选定的 6.12 内核提交](https://github.com/aosp-mirror/kernel_common/blob/105b5745f1d771060aa9fb7f75821f69bb2298fd/build.config.constants)。使用其他分支时，请先核对自己的 `build.config.constants` 和内核 ABI 要求。例如 [android16-6.12 分支](https://android.googlesource.com/kernel/common/+/refs/heads/android16-6.12/build.config.constants) 可能要求 Android 带补丁的 Rust 版本。上游 Rust 与 Android Rust 有差异，需单独验证符号版本、KMI 和厂商模块兼容性。

## 从源码构建

打开 **Actions → 编译 AOSP Clang → Run workflow**。保留默认参数即可构建上述工具链。ARM64 和 x86_64 描述运行 Clang 的主机，`targets` 控制生成代码的目标架构。构建器还会启用主机后端来编译内核的主机工具。

| 输入 | 默认值 | 说明 |
| --- | --- | --- |
| `runner` | `ubuntu-22.04-arm` | 原生 ARM64 或 x86_64，Ubuntu 22.04 或 24.04 |
| `clang_revision` | `r536225` | 也接受 `clang-r536225` 或 `r487747c` |
| `toolchain_ref` | 留空 | llvm_android 补丁集的提交或分支，优先于预设 |
| `llvm_ref` | 留空 | LLVM 源码提交，默认由 AOSP 元数据决定 |
| `targets` | `AArch64;ARM;X86;BPF` | 6.12 GKI 建议保留 AArch64、ARM 和 BPF |
| `projects` | `clang;lld` | 可追加 `;clang-tools-extra` |
| `include_rust` | 开启 | 关闭后仍构建 libclang 和 compiler-rt，省去 Rust、bindgen 和 GKI 脚本 |
| `jobs` | `0` | 按 CPU、内存自动设置并行度，LLVM 链接并行度为 1 |
| `cmake_args` | 留空 | 额外 `-DKEY=VALUE` 参数，含空格的值请加引号 |

兼顾 Ubuntu 22.04 和 24.04 时，选择 22.04 主机构建。`BUILD_INFO.json` 中的 `minimum_glibc` 是从包内所检查 ELF 的符号版本推算的要求。24.04 构建的工具不保证能在 22.04 上运行。完整验证步骤见 [VALIDATION.md](VALIDATION.md)。

### 本机编译

Ubuntu 24.04 需要 Python 3.12+、CMake 3.28+、Clang、lld 和 Ninja。如需 Rust，请先安装 [rustup](https://rustup.rs/)。脚本在构建目录下准备独立工具链，也支持通过 `RUST_SYSROOT` 指定已有的完整 Rust 1.82.0 安装目录。

```bash
sudo apt-get update
sudo apt-get install -y build-essential clang lld cmake ninja-build git patch python3 \
  binutils file xz-utils ca-certificates zlib1g-dev libzstd-dev curl
python3 scripts/build.py all --clang-revision r536225
```

旧内核仅需要 LLVM 时可跳过 Rust。切换版本时用新的 `--work-dir`，避免重复应用补丁。

```bash
python3 scripts/build.py all --clang-revision r487747c --without-rust \
  --work-dir .build-r487747c --output-dir dist
```

`all` 依次执行 `prepare`、`build`、`verify`、`relocation` 和 `package`，默认产物写到 `dist/`。本地可在 `relocation` 之后单独运行 `python3 scripts/build.py compatibility` 和 `python3 scripts/build.py package` 加入 Ubuntu 24.04 容器验证记录。

### 版本和补丁来源

| 版本 | llvm_android 固定提交 | LLVM 基础提交 |
| --- | --- | --- |
| [r536225](https://github.com/msft-mirror-aosp/platform.prebuilts.clang.host.linux-x86/blob/android16-release/clang-r536225/manifest_12833971.xml) | `43ef7af1325b43e13d926d74a89741d4ace5fcf8` | `fc57f88f007497a4ead0ec8607ac66e1847b02d6` |
| [r487747c](https://github.com/msft-mirror-aosp/platform.prebuilts.clang.host.linux-x86/blob/android14-release/clang-r487747c/manifest_10087095.xml) | `8443a75fcd5c80245b194f6510b98a11098fe7fe` | `c4c5e79dd4b4c78eee7cffd9b0d7394b5bedcf12` |

其他无后缀编号会查找 `llvm-r<编号>-release` 或 `llvm-r<编号>`，使用元数据声明的实际版本。其他带后缀版本需在 `toolchain_ref` 中指定对应 manifest 的 `toolchain/llvm_android` 提交。`llvm_ref` 覆盖基础提交时，补丁可能无法应用，构建记录会标记 `custom_llvm_base`。

脚本按 `patches/PATCHES.json` 中的顺序和版本区间应用补丁，失败时停止。旧构建的“整理已编译的 Clang 工具链”工作流只会校验并重新打包已有文件。若旧产物缺少配套 libclang、Rust 或 compiler-rt，请用新工作流重新编译。
