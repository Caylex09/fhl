# 名士名录和头像更新手册

在项目根目录运行以下 PowerShell 命令。抓取、预览和按姓名整理使用 Python 3.11 或更新版本，网站发布还需要 Node.js。本地资源提取另用 QuickBMS 和 UnityPy。

在本地项目中，打开 `名士/名士名单.md` 即可查看已整理的结果。

## 1. 收集公开名录

```powershell
$snapshot = "data/extraction/refresh-$(Get-Date -Format yyyyMMdd-HHmmss)"
python data/fetch-public.py --out $snapshot --official-home
python data/update-roster.py --snapshot $snapshot
```

查看 `fetch-report.json` 和 `roster-diff.json`。快照保留 [BWiki 名士分类](https://wiki.biligame.com/wcfhl/分类:名士)和角色页面、[B 站品级实录](https://www.bilibili.com/video/BV1Ee4y1r7Am/)及[立绘目录](https://www.bilibili.com/video/BV1sS4y1o7rb/)的分集标题、[好游快爆版本历史](https://m.3839.com/gamehistorylog/107046.htm)和[网易官网](https://dream.163.com/)首页。某个来源失败时，其余已取得的文件会保留。

用[官方公告](https://www.taptap.cn/app/187661/topic?type=official)和游戏内名士谱核对姓名、品级及实装状态。B 站投稿时间和版本日志日期仅供查找，确认后再填写上线日期。把已核实的新增或修正写入 `$snapshot/approved-people.json`。直接复制下方结构，再填写真实姓名和公告地址。现有角色未出现在本轮来源里时，名录会保留该角色。

```json
[
  {
    "name": "新名士姓名",
    "rank": "黄",
    "origin": "official",
    "source": "https://www.taptap.cn/"
  }
]
```

`rank` 使用天、地、玄、黄。`origin` 使用 `official`、`wiki`、`archive` 或 `update`。还可填写 `releaseDate`（YYYY-MM-DD）、`aliases`（字符串数组）、`rankSource`、`artworkSource`、`visualSource` 和 `resourceDir`。

## 2. 收集公开头像

```powershell
python data/fetch-portraits.py --out "$snapshot/portraits" --names-json data/people.json --refresh-official --download
```

脚本查询 BWiki 的 `文件:姓名头像.png`，并查找网易官网名士栏使用的公开头像。只想列出候选时去掉 `--download`。如果已保存官网首页，可用 `--official-home "$snapshot/official-site.html"` 代替 `--refresh-official`。官网改版时可用 `--official-js-url` 指定新页面公开加载的脚本。

要同时查询新名士，在命令中加入本轮已核对的名单。

```powershell
python data/fetch-portraits.py --out "$snapshot/portraits" --include-names-json "$snapshot/approved-people.json" --refresh-official --download
```

上面两条头像抓取命令选一条运行。同一输出目录只接受一次抓取。也可用 `--manual-json` 提供已核对的公开图片记录，字段为 `name`、`url`、`source`，可另填 `portraitKind`。请参照脚本中的支持域名。图片源拒绝访问时保留原帖链接。宣传立绘记在 `artworkSource`，官网展示头像和 BWiki 图鉴头像在索引中分别注明。

查看 `portrait-candidates.json` 和 `portrait-fetch-report.json`。状态 `downloaded` 表示图片已通过格式检查并写入快照。`needs_review` 表示角色归属仍待核实。

## 3. 可选的本地资源清点和 PM03FS 提取

```powershell
python data/scan-local-resources.py --launcher-root "D:/Program Files (x86)/fhlLauncher" --out "$snapshot/local-resource-inventory.json"
```

脚本只读版本文本，并记录角色目录、头像、立绘、卡面和 Live2D 资源的位置。输出目录需已存在，且新文件必须在安装目录之外。此步骤不会启动游戏，也不会写入安装目录。

目前公开且已实测的 PM03FS 处理路线来自 [Live2DHub 的忘川资源讨论](https://live2dhub.com/t/topic/3433)。帖子 18 楼提供针对 PM03 文件的 QuickBMS 脚本，工作区保存副本为 `data/extraction/pm03-split.bms`。它把嵌在包里的 UnityFS 部分分离并恢复 UnityFS 头。然后 `data/extract-pm03-assets.py` 先复制每个源包到工作区临时目录、校验副本 SHA-256，再调用 QuickBMS 和 UnityPy 导出 Sprite 与 Texture2D。此方法已成功处理所选图像目录里的 378 个具名 PM03FS 包。

QuickBMS 的公开发布页是 https://aluigi.altervista.org/quickbms.htm。本工作区使用的 `quickbms_4gb_files.exe` SHA-256 为 `3A248AB5F9F1DAE7B999B4098CB623372AE29EBAEFBB72F8C359CF3B72D2B5A7`。更新工具时应从该发布页获取原始包，并与对应脚本一起保存在项目副本中。

```powershell
# 对当前安装重新做完整提取。输出目录必须是新的工作区目录
$out = "data/extraction/batch-pm03-$(Get-Date -Format yyyyMMdd-HHmmss)"
python data/extract-pm03-assets.py --out $out

# 先做小批测试时可用 --limit。大批任务可分批并用 --start-index 跳过前面已处理的 PM03FS 包
python data/extract-pm03-assets.py --start-index 0 --limit 80 --out "data/extraction/pm03-test-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

查看输出中的 `extraction-manifest.json`。`candidateCount` 是可拆的具名 PM03FS 包数，`scannedBundleCount` 还包括跳过的其它包。每条记录留有源包 SHA-256 和导出图 SHA-256。头像位于 `gui/sprites/charactericon` 子目录，优先检查 `__sprite.png`。`__texture2d.png` 是底层纹理，可能带图集边缘。立绘和卡面保存在各自的源目录下。只有确认姓名和图像用途后，才把图像登记到名录。

可用现有资料生成一份按品级组织的名士名单。每位名士占一行，图片以中文姓名保存，Q 版和关联图标单独标注。生成结果不改动网页图鉴使用的名录数据。

```powershell
python data/export-named-people.py --out "名士-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

默认读取 `data/extraction/batch-*` 中的提取清单。若要选择其他批次，传入 `--manifest "$out/extraction-manifest.json"`。可重复传入该参数，指定想合用的所有批次。生成后打开 `名士名单.md` 即可按姓名查看图片。

“378、61、15”仅统计前述头像、立绘、卡面、脸部图和画卷等所选目录，不代表整个安装包的资源数。图像之外另有角色配置、资源路径表、技能表和数据容器，各有自己的格式和加载方式。

本次还在工作区副本上测试了配置合并包。QuickBMS 拆开 `allassetsininitial/configs/combine.bundle` 后，UnityPy 读到 `Character_Info` 文本对象。它包含 4,596 行模型部件到 prefab 路径的对应关系，可抽取出 410 个数字编号与拼音模型目录组合，但不包含中文名或品级。基础资源和本地补丁共见到 454 个和 20 个角色目录，其中 145 个编号已经通过项目中的人工姓名表对应到名录，不能把这 145 个对应误说成从图片资源里自动解出的结果。`configs/combine.bundle` 可读到资源路径表、战斗材质表和融合材质表，资源路径表约 102,865 行。这里能补充资源编号和模型路径，无法独自证明当前名士名单。

独立的 `character_info.bytes.bundle`、`character_material_info.bytes.bundle`、`asset_path_info.bytes.bundle` 和已抽查技能包带 `PM03EN` 签名。外层合并包能解开，不表示里面的独立配置资源也能解码。`dataBin/data99.bytes`、`ci.data`、`ds.data` 等也不是普通文本；未运行游戏或尝试提取密钥。文件在本地只说明有文件副本，不代表它们都是明文、同一种格式或由同一个工具处理。

角色目录也含猫形、NPC、旧版和变体资源。同一角色可能使用多个内部编号。资源存在不等于名士已正式公开，资源未出现在已扫描目录也不等于不存在。公开的 [ZenHAX 讨论](https://zenhax.com/viewtopic.php%40t%3D15014.html)提到 Fenghua.exe，但稳定附件下载仍未验证，示例用法需要 `global-metadata.dat`。此处只整理已能确认的结果，不尝试对 PM03EN 或其他编码数据做密钥破解。

网易官方在 2026 年 10 月发布过关于未公开游戏资源被擅自拆解和传播的声明，可参见[声明转载页](https://sina.cn/news/detail/5356464768025576.html)。使用和分享素材时请限于已经正式公开的内容，不要传播未公开版本资源。

## 4. 预览并发布

运行一次不带 `--avatar` 的预览后，也可在 `roster-diff.json` 的 `newAvatarCandidates` 中查看缺图名士的候选。从报告复制选中记录的 `name` 和 `path`，换掉下面的示例值。每张图片用一个 `--avatar` 参数。没有新增头像时可省略该参数。

```powershell
python data/update-roster.py --snapshot $snapshot --avatar "姓名=images/实际文件名.png"
python data/update-roster.py --snapshot $snapshot --avatar "姓名=images/实际文件名.png" --apply
npm run check
```

先查看差异报告，再运行含 `--apply` 的命令。发布会更新名录 JSON 和网页数据。之后可重新生成按姓名整理的本地名单。公开图片保留原始来源，转载时请确认使用授权。
