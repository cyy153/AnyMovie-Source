# AnyMovie 数据源（个人测试）

个人测试用途，仅收集公开可访问的接口地址，**不托管、不存储、不转码任何影视内容**。

供 [AnyMovie](https://github.com/OMOBruce/anymovie-releases)（TVBox / CatVod 兼容播放器）导入使用的影视点播数据源。

## 订阅地址

多仓入口（App 里添加这一个即可）：

```
https://raw.githubusercontent.com/cyy153/AnyMovie-Source/main/source/index.json
```

单仓配置（直接导入这份也能用）：

```
https://raw.githubusercontent.com/cyy153/AnyMovie-Source/main/source/source.json
```

直播源已内置在配置里，指向本人另一个直播仓库：

```
https://raw.githubusercontent.com/cyy153/IPTV/main/aptv-merged.m3u
```

## 数据源怎么来的

1. 每天自动拉取仍在维护的 TVBox 配置（含多仓，会逐层展开）
2. 相对路径统一补全为绝对地址
3. CMS 类站点逐个请求接口校验：返回正常、能读到分类的才保留
4. JS 类站点按名称特征挑选影视向的常用源（4K、荐片、路飞、豆瓣、影视、剧场、纪录等）
5. 输出 `source/source.json`（点播源 + 解析 + 直播）与状态报告 `data/status.json`

## 自动维护

- 每天北京时间 **05:00** 自动运行，重新校验、替换失效站点
- 想立刻刷新：仓库 → Actions → **自动更新影视数据源** → Run workflow
- 订阅地址固定不变，App 端重新导入或重启即可拿到最新列表

## 已知限制

- 站点来自公开配置，可用性随时间波动，脚本每天自动剔除失效项
- JS 类站点依赖播放器自带的 JS 引擎，需 App 版本支持 drpy/CatVod 引擎
- 纪录片数量取决于上游站点是否提供该分类，脚本优先保留带「纪录/纪实」分类的站点
- 影视内容版权归原权利人，本仓库仅做地址聚合，仅供个人测试与学习，请勿用于商业用途或公开传播
