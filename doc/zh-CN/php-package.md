[English](../php-package.md) · **简体中文**

# PHP：PicoHarness Package

状态：**格式草案**，2026-12-07。本文定义 PicoHarness v2.0 应用的打包边界，不是
冻结的文件格式。

格式名为 **PHP（PicoHarness Package）**，文件扩展名固定为 **`.phpkg`**。由于
“PHP” 也是编程语言，格式和文档名称保留 “PHP”，文件使用 `.phpkg`；直接使用
`.php` 会与 PHP 源文件和 Web 服务器的 MIME 处理冲突。CLI 命令名仍待定（例如
`ph-pkg`）。

## 1. 目的

PHP 包是一个可分发单元，包含在 PicoHarness v2.0 板卡上运行应用所需的全部内容：

- MCU 侧应用镜像或可加载模块；
- FPGA bitstream 及其身份；
- PHEE 事件引擎程序；
- 上位机协议 schema 和客户端支持；
- 测试、夹具、文档和构建元数据；
- 用于校验的签名和哈希。

包必须可复现、带版本、感知硬件，并且用户机器上无需 FPGA 或 MCU 工具链即可加载。

## 2. 包布局

包是使用确定性路径的 ZIP 归档（`.phpkg`）：

```text
manifest.json
mcu/
  app.bin
  app.json
fpga/
  bitstream.bin
  bitstream.json
phee/
  program.phee
  phee.json
host/
  proto/
  python/
  rust/
tests/
docs/
META-INF/
  hashes.json
  signature.ed25519
```

规则：

- 路径相对、规范化、确定；禁止绝对路径、`..` 或符号链接。
- `manifest.json` 是权威描述。`META-INF/hashes.json` 重复产物哈希，使简单校验器
  无需解析完整 manifest 即可检查归档。
- `META-INF/signature.ed25519` 对规范化 manifest 加哈希列表签名。
- 仅当 manifest 声明对应产物已存在于设备并由哈希固定时，包才可以省略 `mcu/`、
  `fpga/` 或 `phee/`。优先使用自包含包。

## 3. Manifest

示例（说明性，不是最终格式）：

```json
{
  "format_version": 1,
  "name": "spi-flash-analyzer",
  "version": "0.1.0",
  "vendor": "example",
  "license": "MIT",
  "description": "SPI flash traffic analyzer with PHEE triggering",
  "compatibility": {
    "board_revisions": ["v2.0"],
    "mcu": {
      "family": "ch32h417",
      "variant": "CH32H417QEU6",
      "api_level": 3,
      "min_ram_kib": 256
    },
    "fpga": {
      "family": "gowin-gw5at",
      "device": "GW5AT-60",
      "package": "PG484A",
      "bitstream_id": "0123456789abcdef"
    },
    "phee": {
      "isa_version": 1,
      "min_rules": 16
    },
    "protocol": {
      "name": "picoharness.v2",
      "min_minor": 0
    }
  },
  "artifacts": [
    {
      "path": "mcu/app.bin",
      "type": "mcu-app",
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "size": 131072,
      "load": {"mode": "module", "entry": "app_main"}
    },
    {
      "path": "fpga/bitstream.bin",
      "type": "fpga-bitstream",
      "sha256": "1111111111111111111111111111111111111111111111111111111111111111",
      "size": 1048576,
      "bitstream_id": "0123456789abcdef"
    },
    {
      "path": "phee/program.phee",
      "type": "phee-program",
      "sha256": "2222222222222222222222222222222222222222222222222222222222222222",
      "size": 4096
    }
  ],
  "resources": {
    "fpga": {"lut": 12000, "bram_kib": 128, "dsp": 8},
    "phee": {"rules": 32, "states": 8, "counters": 4, "timers": 4, "outputs": 8},
    "streams": [
      {"id": "capture", "direction": "in", "format": "packed-8", "max_mbps": 2400}
    ]
  },
  "build": {
    "source": "https://example.invalid/picoharness-apps",
    "commit": "0000000000000000000000000000000000000000",
    "toolchains": {"mcu": "wch-gcc-...", "fpga": "gowin-eda-...", "phee": "phee-cc-1"},
    "reproducible": true
  },
  "security": {
    "signature": "ed25519",
    "key_id": "vendor-key-2026",
    "anti_rollback": 3
  }
}
```

Manifest 规则：

- 示例中的 `mcu`/`fpga` 字段使用首次选型（CH32H417QEU6 + GW5AT-60 PG484A）；
  它们是示例，不是强制组合。
- 除非 `format_version` 规则允许，未知顶层字段被拒绝；未知产物类型被拒绝。
- `compatibility` 必填。包必须声明构建时针对的 MCU 系列、FPGA 系列/器件、PHEE
  ISA 和协议范围。
- `resources` 是声明的预算，不是请求。设备加载前会对照 PHEE 和 FPGA 容量检查。
- `artifacts` 按内容寻址。`sha256` 必填；签名覆盖 manifest 和哈希列表。
- `load.mode` 为 `full-image`、`module`、`xip` 或 `vm`（见第 5 节）。
- `security.anti_rollback` 是单调递增计数器；设备拒绝低于已存计数器的包，除非
  显式进入恢复模式。

## 4. 生命周期

```mermaid
sequenceDiagram
    participant H as 上位机（phd）
    participant M as MCU
    participant F as FPGA
    H->>M: GetCapabilities
    M-->>H: MCU API、FPGA ID、PHEE 容量、当前 PHP
    H->>M: LoadPackage（manifest、产物流）
    M->>M: 校验签名、哈希、兼容性、资源
    M->>F: 停止流和输出
    M->>F: bitstream_id 不同则加载
    M->>F: 加载 PHEE 程序并提交
    M->>M: 安装或切换 MCU 应用镜像
    M-->>H: PackageReady / PackageError
    H->>M: Start(app)
    M->>F: 武装 PHEE 和流
    F-->>M: 事件和样本
    M-->>H: 控制响应、流、事件
```

生命周期规则：

- 加载分两阶段：先**校验/暂存**，再**提交**。提交前失败则保留上一个包继续运行。
- 重配置 FPGA 或切换 MCU 应用前，设备停止目标输出和流，输出进入安全状态。
- 如果 MCU 应用镜像需要重启或重新枚举，包必须声明；MCU 支持模块加载时，正常
  应用切换应避免重新枚举。
- 上位机可把包保存在按内容寻址的存储中，按需流式传输产物；设备也可把包存入
  Flash 槽。
- 失败时设备返回结构化错误（`INCOMPATIBLE`、`SIGNATURE`、`HASH`、`RESOURCE`、
  `LOAD`、`TIMEOUT`、`ROLLBACK`），并恢复上一个包或黄金镜像。

## 5. MCU 动态加载

MCU 负责 USB3、协议处理、包管理和其他 CPU 工作。运行应用专属 MCU 代码有四种
可行方式：

| 模式 | 机制 | 优点 | 缺点 |
| --- | --- | --- | --- |
| `full-image` | 双 Bank 固件切换 + bootloader | 简单、健壮、复位隔离彻底 | 需重启/重新枚举，切换较慢 |
| `module` | 位置无关模块 + 稳定系统调用表 + MPU | 切换快，无需重新枚举 | 需要 MPU、ABI 纪律和链接器工作 |
| `xip` | 从外部 QSPI Flash 原地执行，带缓存 | 应用大，无需完整复制到 RAM | Flash 延迟/缓存行为，需外部存储 |
| `vm` | MCU 运行时中的字节码 VM | 可移植、可沙箱 | 较慢、内存开销，不适合实时 |

建议：

- 首板先用 `full-image`。这是验证 PHP 加载、签名、回滚和版本管理风险最低的方式。
- MCU 和工具链选定、MPU/ABI 设计完成后再加 `module` 或 `xip`。
- **不要**把 `vm` 用于 PHEE 或实时工作；PHEE 是硬件。VM 只可能用于配置或上位机
  自动化。
- 内部 Flash 有限的 MCU（例如 960 KB）可能放不下真正的双 Bank 镜像。使用外部
  QSPI Flash、压缩镜像，或带黄金恢复镜像的单 Bank bootloader。

包格式把模式放在 manifest 中，使同一 schema 服务四种路径。

## 6. FPGA bitstream 与 PHEE 程序

- **Bitstream 身份。** `bitstream_id` 是 gateware 设计与工具链版本的哈希
  （Glasgow 使用 8 字节 BLAKE2s 摘要）。若运行中的 ID 匹配，MCU 跳过下载。
- **加载路径。** MCU 通过 SPI/JTAG 或专用配置接口配置 FPGA。SRAM 加载快但易失；
  Flash 加载持久。首板应同时支持。
- **健康检查。** 配置后，MCU 读取已知寄存器或 bitstream magic，确认基础设施
  存活，而不只是 FPGA 报告 done。
- **PHEE 程序。** 上位机把 PHEE 源编译为带版本的二进制。MCU 校验头部、ISA
  版本、资源预算和 CRC，再加载到 FPGA 程序存储区。程序双缓冲，在帧/触发边界
  提交。
- **回读。** MCU 可读回 PHEE 计数器、状态和最近 N 个事件，用于诊断和 PHP
  一致性测试。
- **部分重配置**不在首板范围；带 ID 检查的完整 bitstream 加载更简单且足够。

## 7. 版本

| 版本 | 所属 | 含义 |
| --- | --- | --- |
| `format_version` | PHP | 包布局和 manifest 规则 |
| `package_version`（manifest 的 `version`） | 应用 | 应用的语义版本 |
| `mcu_api_level` | MCU 固件 | 上位机↔MCU 接口不兼容变更时递增 |
| `fpga_bitstream_id` | FPGA gateware | bitstream 的内容/工具链身份 |
| `phee_isa_version` | PHEE | 程序编码和语义 |
| `protocol` 范围 | 上位机↔MCU | 控制/流/事件 schema 兼容性 |
| `anti_rollback` | 安全 | 接受的最低包世代，单调递增 |

兼容性是合取：板卡版本、MCU 系列与 API level、FPGA 系列/器件与 bitstream ID、
PHEE ISA、包格式和协议范围必须全部匹配。声明资源超过设备发现容量的包会被
上位机拒绝加载。

## 8. 安全

- **签名。** 对规范化 manifest 和哈希列表使用 Ed25519。包携带 `key_id`，设备有
  信任库。仅显式开发者模式允许未签名包。
- **哈希。** 每个产物使用 SHA-256；校验器在解析任何二进制前先验证哈希列表。
- **防回滚。** manifest 和设备安全存储中的单调计数器。降级需要显式恢复操作。
- **隔离。** 可用时使用 MCU 的 MPU/安全启动；否则用 `full-image` 加 bootloader
  和看门狗提供隔离边界。
- **FPGA。** 所选 FPGA 支持时使用 bitstream 认证/加密；否则在 MCU 中校验哈希，
  配置后使用挑战/响应健康检查。
- **恢复。** 在受保护 Flash 中保留黄金 MCU 镜像和已知良好的 FPGA bitstream。
  包加载失败不得变砖。
- **原子安装。** 写新槽、校验、切换指针、保留旧槽；绝不原地覆盖运行中的镜像。

## 9. 构建与分发

- 固定 MCU、FPGA 和 PHEE 工具链版本，记录在 `build.toolchains`。
- 在 CI 中构建；发布包、SBOM 和可选源码归档。
- 在独立步骤中哈希和签名；构建机不持有签名密钥。
- 上位机存储按内容寻址（包的 `sha256`）。安装可离线；注册表可选。
- 文件扩展名固定为 `.phpkg`。CLI 名称待定：建议 `ph-pkg`，避免与 PHP 语言的
  `php` 命令冲突。
- 包可携带由 `host/proto/` 生成的 Python/Rust 上位机插件；设备从不执行上位机
  代码。

## 10. 与 Glasgow 的关系

| Glasgow | PHP |
| --- | --- |
| Applet 类，含 `build`/`setup`/`run` | Manifest + MCU 应用 + bitstream + PHEE + 上位机客户端 |
| 所有 Applet 共用固定 FX2 固件 | 应用专属 MCU 镜像/模块 |
| 运行时在上位机现场构建 gateware | 预构建、签名 bitstream；可选源码构建 |
| 8 字节 bitstream ID 与缓存 | `fpga_bitstream_id` 与按内容寻址的包存储 |
| `bcdDevice` 中的固件 API level | manifest 和能力响应中的 `mcu_api_level` |
| Python entry-point Applet | 带版本的第三方 PHP 包 |
| 仿真 + 硬件夹具 | PHEE 仿真器 + PHP 一致性套件 |

## 11. 待定问题

1. CLI 命令名：`ph-pkg`，或其他。
2. 首板 MCU 加载模式：`full-image` 还是 `module`。
3. 设备侧包存储：Flash 槽、外部 QSPI，还是仅上位机驻留。
4. 签名/密钥模型：单一厂商密钥、每应用密钥，还是用户信任库。
5. 后续是否支持 FPGA 部分重配置。
6. 包产物的压缩/加密。
7. MCU API level 与 PHEE ISA 变更的兼容策略。
8. 包中可以携带多少上位机代码，以及如何沙箱化。

## 12. 来源

- [Glasgow Interface Explorer 参考](glasgow-reference.md)
- [PicoHarness v2.0 主板](v2-mainboard.md)
- [PHEE 事件引擎](phee.md)
- 用户指示，2026-12-07；本地存档于 `doc/agent/raw/`（未跟踪）。
