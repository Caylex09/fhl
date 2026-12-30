# 《忘川风华录》名士与头像资料说明

首轮公开资料核对日期为 2026 年 12 月 29 日。名士名录统一收录天、地、玄、黄四品。公开来源可能遗漏角色或较新的调整。

名录共收录 156 位名士，包含 9 位黄品。每位名士的头像和缺图状态可在图鉴中按姓名查看。

- [BWiki 名士图鉴](https://wiki.biligame.com/wcfhl/名士图鉴)和[名士谱](https://wiki.biligame.com/wcfhl/名士谱)用于核对历史条目和部分头像。
- [游戏内名士档案实录](https://www.bilibili.com/video/BV1Ee4y1r7Am/)和[名士立绘实录](https://www.bilibili.com/video/BV1sS4y1o7rb/)是玩家提供的交叉来源，分别用于核对品级与角色显示名称。小乔和大乔按实录中的调整后品级地品收录。
- [网易游戏官网](https://dream.163.com/)、[官方 TapTap 公告](https://www.taptap.cn/app/187661/topic?type=official)及[版本历史](https://m.3839.com/gamehistorylog/107046.htm)用于补录新名士。名录仅填写已确认的上线日期。
- 公开头像来自旧图鉴或网易官网。名录记录了头像路径及来源。公开宣传立绘保留原帖链接。图像版权归相应权利人。
- 后续整理请见同项目的 [版本更新与获取方法](UPDATE.md)。

## 本地资源检查

只读盘点 fhlLauncher/wcfhl/wcfhl_Data 下的基础资源与本地补丁。StreamingAssets/bundles 的资源版本为 1543011p4，Local/patch 的资源版本为 1570152p4。两处角色编号来自 character 目录的可见名称。基础安装的 gui/sprites/charactericon 目录包含 97 个 .bundle 文件和 1 个 .manifest。头像图集文件 combine.bundle 已复制到工作区并比对过 SHA-256。现有工具未能读取该包的图像。另检查了 3 个可解析的标准 Unity 资源文件，已读取对象中未发现名士头像或名录，另有 6 个纹理对象未能读取。

本地盘点保存在 `extraction/local-resource-inventory.json` 中，其中记录了角色目录、头像文件、立绘相关文件和 Live2D 目录。145 位名士与本地角色目录建立了对应关系。找到角色资源并不能确认目前可获取该名士。模拟器未启动，安装目录中的文件未被修改。

这轮检查涵盖了主界面立绘、战斗立绘、卡面、脸部图和画卷。所选图片目录共扫描 454 个资源包。后续从其中 378 个具名 PM03FS 包的工作区副本提取图像。61 个 PM03EN 包和 15 个合并包未处理。覆盖范围以导出记录为准。
