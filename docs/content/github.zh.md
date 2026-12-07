---
title: GitHub 自动化
linkTitle: GitHub
description: 仓库怎么建、哪些文件上传哪些不传、固件怎么在云端自动编译、这个网站怎么自动发布。每一步做了什么、为什么这样做、出过什么问题。
eyebrow: 上线
weight: 80
---

{{< note ok >}}
- **仓库**：[github.com/BriceLucifer/keyboard](https://github.com/BriceLucifer/keyboard)
- **网站**：[bricelucifer.github.io/keyboard](https://bricelucifer.github.io/keyboard/)（就是你正在看的这个）
- **固件**：[Actions](https://github.com/BriceLucifer/keyboard/actions) → Firmware (ZMK) → 最新一次成功的运行 → 页面底部 Artifacts 里的 `firmware`
{{< /note >}}

## 总览

推到 GitHub 以后，两件事会自动发生：

<div class="flow">
<div class="fbox"><small>本机</small><b>改设计</b><span>重跑生成脚本和全部检查，确认都是 PASS</span></div>
<div class="farrow">git push<br>→</div>
<div class="fcol">
<div class="fbox"><small>GitHub · firmware.yml</small><b>Firmware (ZMK)</b><span>在 ZMK 官方 Docker 镜像里编译 → <code>firmware.zip</code>（左半、右半、settings_reset 三个 .uf2）</span></div>
<div class="fbox"><small>GitHub · pages.yml</small><b>Website (GitHub Pages)</b><span>Hugo 构建 → <code>check_site.py</code> 检查 → 通过才发布到 bricelucifer.github.io/keyboard</span></div>
</div>
</div>

| 改了什么 | 触发哪个 workflow | 做什么 | 结果在哪 |
|---|---|---|---|
| `firmware/zmk-config/` | `.github/workflows/firmware.yml` | 编译 3 个固件 | Actions 页面里这次运行的 Artifacts |
| `docs/` | `.github/workflows/pages.yml` | 构建网站、检查、发布 | 网站自动更新 |
| PCB、外壳等其他文件 | 不触发 | 这些在本机由脚本生成、检查后提交 | 仓库里的文件本身 |

两个 workflow 都只在相关目录有改动时运行，改 PCB 不会白白编译一次固件。也可以在 Actions 页面选中 workflow，点 **Run workflow** 手动运行。

## 第一步：建仓库、推上去

在 GitHub 网页上新建一个**空仓库** `keyboard`，GitHub 会给出一段命令。这个项目实际运行的是：

```bash
cd ~/Nexus/keyboard
git init
git add -A                     # 按 .gitignore 过滤后，大约 180 个文件
git commit -m "first commit"
git branch -M main             # 默认分支叫 main
git remote add origin git@github.com:BriceLucifer/keyboard.git
git push -u origin main        # -u：以后直接 git push 就行
```

和 GitHub 给的模板相比，有两处不同：

- **跳过了 `echo "# keyboard" >> README.md`**：模板假设仓库是空的，而这里早就有一份完整的中文 README，这一行会在它末尾再追加一个 `# keyboard` 标题；
- **用 `git add -A` 而不是 `git add README.md`**：要上传的是整个项目，前提是先写好 `.gitignore`（见下一步）。

远程地址用的是 SSH（`git@github.com:...`），本机已经配好 SSH 密钥，推送不需要输入密码。

## 第二步：决定哪些不上传

项目目录一共一点多 GB，真正属于设计的只有约 50MB。`.gitignore` 把其余的挡在外面：

| 不上传的 | 大小 | 为什么 | 需要时怎么恢复 |
|---|---|---|---|
| `node_modules/`、`pcb/node_modules/` | 约 850MB | npm 依赖（Ergogen、tscircuit） | `npm install` |
| `.venv/` | 约 200MB | Python 虚拟环境 | 重新建虚拟环境，`pip install` |
| `vendor/` | 约 87MB | 第三方参考资料：Seeed 规格书 PDF、厂商 3D 模型、Corne 和 ZMK 源码副本。版权不属于本项目，不随仓库分发 | 从各自的官方仓库、官网重新下载 |
| `pcb/.claude/`、`pcb/.agents/` | 约 240 个文件 | `tsci init` 自动装的 AI 助手说明文件，属于 tscircuit | `tsci init` |
| `pcb/debug/`、`docs/public/` | | 调试草稿；网站构建产物（云端会重新构建） | `hugo -s docs` |

推送前还做了三项检查：

- 扫描要上传的文件，没有密钥、令牌，也没有本机的绝对路径；
- 最大的单个文件是 7.2MB（立创 EDA 工程压缩包），远低于 GitHub 单文件 100MB 的上限；
- 通过检查的两份 `pcb/dist/*/circuit.json` 特意加进了仓库（tscircuit 默认不提交构建产物）。这样别人克隆下来只装一个 shapely，就能重跑 [20 项 PCB 检查]({{< relref "ai-pcb" >}})，不用先装 tscircuit。

{{< note warn >}}
**这里出过一个错。** 第一版 `.gitignore` 写的是 `vendor/`。这条规则会匹配**任何层级**叫 vendor 的文件夹，于是 `docs/static/vendor/`（网站的 3D 查看器脚本）也没上传。网站的检查发现 3D 页面引用的脚本不存在，失败，这一版没有发布出去。改成 `/vendor/`（只匹配仓库根目录）后，第二次发布成功。
{{< /note >}}

## 第三步：固件自动编译

### 为什么不直接用 ZMK 官方模板

ZMK 官方的做法是：仓库根目录就是 zmk-config（根目录有 `config/west.yml`、`build.yaml`、`zephyr/module.yml`），workflow 只写一行，调用 ZMK 的 `build-user-config.yml`。

这个仓库把 PCB、外壳、固件、网站放在一起，固件配置在 `firmware/zmk-config/`。读了 ZMK v0.3 的 `build-user-config.yml` 源码以后，发现它不支持这种结构：

- 它只检查**仓库根目录**有没有 `zephyr/module.yml`，有才把仓库当作 Zephyr 模块加载。这把键盘的定义（`boards/shields/nexus42/`）就是靠这个被找到的；
- 它用 `mkdir "${base_dir}/${config_path}"` 建配置目录，没有 `-p`，所以 `config_path` 不能是 `firmware/zmk-config/config` 这样的多级路径。

所以写了自己的 `.github/workflows/firmware.yml`：**步骤和官方一一对应，只改路径**。

| 官方步骤 | 这里 | 说明 |
|---|---|---|
| 用 yq 读 `build.yaml`，生成编译矩阵 | 读 `firmware/zmk-config/build.yaml` | 3 个组合：左半（带 ZMK Studio）、右半、settings_reset |
| 在 `zmkfirmware/zmk-build-arm:stable` 容器里编译 | 同 | ZMK 官方 Docker 镜像，自带编译器和 west |
| 把 `config/` 复制到独立的临时工作区 | 复制 `firmware/zmk-config/config/` 到 `/tmp/zmk-ws/config` | west 工作区和仓库分开 |
| 缓存 Zephyr、ZMK 等模块 | 同，缓存键取 `west.yml` 的哈希 | 第一次要下载，之后直接用缓存 |
| `west init -l` → `west update` → `west zephyr-export` | 同 | 拉取 `west.yml` 锁定的 ZMK v0.3 和 Zephyr |
| `west build ... -DZMK_EXTRA_MODULES=仓库根目录` | `-DZMK_EXTRA_MODULES=…/firmware/zmk-config` | **唯一实质改动**：把 zmk-config 作为 Zephyr 模块加载 |
| 上传每个固件，再合并成一个 `firmware` 下载包 | 同 | |

编译那一步的核心：

```yaml
- name: West build (${{ matrix.shield }})
  working-directory: /tmp/zmk-ws
  run: |
    west build -s zmk/app -d "$BUILD_DIR" -b "${{ matrix.board }}" \
      ${{ matrix.snippet && format('-S {0}', matrix.snippet) || '' }} \
      -- -DZMK_CONFIG="$WS/config" -DSHIELD="${{ matrix.shield }}" \
         -DZMK_EXTRA_MODULES="$GITHUB_WORKSPACE/$ZMK_CONFIG_DIR" ${{ matrix.cmake-args }}
```

`firmware/zmk-config/.github/workflows/build.yml` 是官方模板那一行版本。GitHub 只读仓库根目录的 `.github/workflows/`，所以它不会运行；留着它，是为了以后想把 zmk-config 单独拆成一个仓库时直接能用。

### 第一次编译的结果

在这之前，固件只经过了静态检查（Zephyr 的 dtlib 能查设备树语法和引用，但查不了 Kconfig、驱动这类只有编译时才暴露的问题）。推上去以后第一次真正编译：

{{< stats >}}
3 / 3|全部成功，第一次就通过
3 分 58 秒|整次运行；三个固件并行编译
179 KB|左半（压缩后），带 ZMK Studio，所以比右半大
131 KB|右半（压缩后）
{{< /stats >}}

| 编译 | 用时 | 产物 |
|---|---|---|
| `nexus42_left`（主控，带 ZMK Studio） | 3 分 31 秒 | `nexus42_left-seeeduino_xiao_ble-zmk.uf2` |
| `nexus42_right` | 3 分 37 秒 | `nexus42_right-seeeduino_xiao_ble-zmk.uf2` |
| `settings_reset`（清除配对） | 2 分 59 秒 | `settings_reset-seeeduino_xiao_ble-zmk.uf2` |

### 下载和刷机

1. 打开 [Actions](https://github.com/BriceLucifer/keyboard/actions)，左边选 **Firmware (ZMK)**，点最新一次带绿色对勾的运行；
2. 拉到页面底部 **Artifacts**，下载 `firmware`（需要登录 GitHub），解压得到三个 `.uf2`；
3. USB 接上一半，**快速按两下 XIAO 的复位键**（底板开窗处，用牙签按），电脑上会出现一个 U 盘；
4. 把对应的 `.uf2` 拖进去，它会自动重启。左右各刷一次；
5. 配对乱了的时候：两半都先刷 `settings_reset`，再刷回各自的固件，然后在 Mac 上删掉旧的配对重新连。

Artifacts 默认保留 90 天，过期了在 Actions 里点 **Run workflow** 重新编译一次即可。

## 第四步：网站自动发布

`.github/workflows/pages.yml` 分两个任务：

**构建（build）**

1. 检出仓库；
2. 安装 **Hugo 0.171.1**，和本机 Homebrew 的版本完全一致，避免“本机好的，线上坏了”；
3. `actions/configure-pages`：读取仓库的 Pages 设置；
4. `hugo -s docs`：构建到 `docs/public/`；
5. **`python3 docs/check_site.py`**：中英文页面一一对应、所有站内链接和资源都存在、英文页正文里没有中文、3D 模型都被引用。**任何一项 FAIL，workflow 就停在这里，不会发布，线上保持上一版**；
6. `actions/upload-pages-artifact`：把 `docs/public/` 打包。

**发布（deploy）**

7. `actions/deploy-pages`：把包发布到 GitHub Pages。

权限只给了需要的：`contents: read`（读代码）、`pages: write`（写 Pages）、`id-token: write`（deploy-pages 用它向 GitHub 证明身份）。`concurrency: pages` 保证两次推送不会同时发布。

### 为什么键位图和 3D 模型不在云端生成

网站用到的键位图、图片、3D 模型由 `docs/gen_assets.py` 从设计文件生成，需要整条流水线的工具（tscircuit、manifold3d、trimesh 等）。在云端重装一遍又慢又容易出问题，所以做法是：设计改动后在本机生成并检查，把结果（约 24MB 的 3D 模型）提交进仓库；云端只负责把 Markdown 构建成网页。

### 一个只在发布时才会出现的坑

GitHub 官方的 Hugo 示例会给 Hugo 传 `--baseURL https://<用户名>.github.io/<仓库名>/`。照做以后，在本机先按云端的方式构建了一遍，`check_site.py` 立刻报了 5 个死链：

```text
FAIL 站内链接和资源 292 个都存在，缺 [('index.html', './keyboard/'), ('index.html', './keyboard/en/'), …]
```

原因是这个站点在 `hugo.toml` 里开了 `relativeURLs`，所有链接本来就是相对路径；再传一个带子路径的 baseURL，Hugo 会把 `/keyboard/` 再拼一次，变成 `./keyboard/...`。去掉 `--baseURL` 以后 293 个链接全部正常。这个错误**在推送之前**就被抓住了，没有上线过。

### 一次性的设置

GitHub Pages 要在仓库的 **Settings → Pages → Build and deployment → Source** 里选 **GitHub Actions**。workflow 自带的权限开不了 Pages，这一步只能在网页上做一次。这个仓库已经设置好了。

## 日常怎么用

```bash
# 1. 改设计，然后在本机按顺序重跑流水线（完整命令见“复现与进度”），确认全部 PASS
.venv/bin/python firmware/gen_zmk.py          # 例如改了键位
.venv/bin/python docs/gen_assets.py           # 重新生成键位图和 3D 模型
hugo -s docs && .venv/bin/python docs/check_site.py

# 2. 提交并推送
git add -A
git commit -m "改了什么"
git push

# 3. 等几分钟：固件在 Actions 里下载；网站自动更新
```

## 出问题时看哪里

| 现象 | 原因 | 怎么办 |
|---|---|---|
| 网站 workflow 在 configure-pages 失败 | Pages 没有开启，或者来源不是 GitHub Actions | 按上面“一次性的设置”打开，然后在 Actions 里 **Re-run** |
| 网站 workflow 在 Check site 失败 | 有死链、缺翻译、中英文页面没对上 | 本机运行 `hugo -s docs && python3 docs/check_site.py` 复现，日志里会写缺什么 |
| 固件 workflow 失败 | 键位、设备树或 Kconfig 有问题 | 点开失败的那个任务看 **West build** 步骤的日志；**Kconfig actually used** 步骤会打印实际生效的全部配置 |
| 固件编译特别慢 | 第一次运行，或者改了 `west.yml`，缓存没命中 | 正常现象，之后会用缓存 |

## 安全和隐私

- 仓库是公开的，里面的所有文件任何人都能看到。推送前已经确认没有密钥和本机路径；
- workflow 只用了 GitHub 官方的 `actions/*` 和 ZMK 官方的 Docker 镜像，没有用第三方的 action；
- 写 Pages 的权限只在网站 workflow 里打开，固件 workflow 只需要读代码。
