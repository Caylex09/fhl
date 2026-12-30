# 忘川工具箱

忘川风华录玩家工具静态网站，包含灵器洗练清单、名士图鉴和灵器图鉴。无需 Vite 或 npm 依赖。Node.js 22 用于生成和测试静态网页。

## 本机预览

在 Windows PowerShell 的项目目录运行 npm run check，然后运行 npm run preview -- fhl。打开 http://127.0.0.1:4173/fhl/。fhl 是仓库名，更换仓库名时改成实际名称即可。预览会模拟 GitHub Pages 仓库子路径，检查图片、样式、脚本和页面链接。关闭预览按 Ctrl+C。

三个工具的地址为 /fhl/reforge/、/fhl/people/ 和 /fhl/gear/。它们由各自目录内的 index.html 提供，直接打开或刷新都能访问。旧的 .html 链接仍可跳转到新地址。

## 生成可上传的网站

运行 `npm run build` 后，将 `dist/` 中的全部内容上传到静态托管站点的发布目录，包括 `.nojekyll`。运行 `npm run check` 也会重新构建，并执行语法检查和测试。

## GitHub Pages 自动发布

1. 将项目源代码推送到 GitHub 仓库的 main 分支。
2. 打开 Settings → Pages，将 Build and deployment 的 Source 设为 GitHub Actions。
3. 推送到 main 后，.github/workflows/deploy-pages.yml 会运行 npm run check 并发布 dist。也可从 Actions 手动运行 Build and deploy static site。
4. 在 Pages 设置页查看部署网址。项目站一般使用 https://用户名.github.io/仓库名/ 地址。

### 将首次部署连接到现有仓库

工作副本若尚无 `.git` 目录，先在项目根目录运行以下命令。将 `<你的 GitHub 用户名>` 替换成仓库所有者。若 GitHub 登录流程提示认证，请在 GitHub 官方页面完成登录。

```powershell
git init -b main
git add .
git commit -m "Prepare static site for GitHub Pages"
git remote add origin https://github.com/<你的 GitHub 用户名>/fhl.git
git push -u origin main
```

提交前可用 `git status --short` 查看待提交文件。`.gitignore` 会排除整份 `dist/` 和开发提取目录。GitHub Actions 每次推送到 `main` 时运行 `npm run check`、生成 `dist/`，并发布到 GitHub Pages。

Actions 会单独上传 dist 作为 Pages 构建产物，所以无需将它提交到源码仓库。发布包不会包含本地头像采集快照、Unity 资源包、研究脚本和旧备份文件。

## 维护网站

- src/site-template.html 保存共用页眉、导航、页脚和 tab 图标。统一更换浏览器标签图标只改这一处。
- src/pages/ 保存各页正文，src/pages.json 保存标题、导航文字和页面脚本配置。
- data/people.json 与 data/gear.json 保存公开图鉴资料。修改资料后，运行 node data/build.mjs 更新页面数据，然后运行 npm run check。
- 名士资料的更新流程见 data/UPDATE.md。灵器资料的来源与适用范围见 data/gear.json。
