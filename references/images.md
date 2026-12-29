# 收藏室图片规范

## 逐间策划

先保存每张图的独立提示词。列明人物、主藏品、人物关联物件及其位置、房间特色、关联影片与海报来源。不要给整组套用同一背景。

按出场顺序给交付文件加两位数字前缀，如 `images/01-brad-pitt.png`、`images/02-damson-idris.png`。出场序号只写进文件名。整理提示词时将排序信息与画面描述分开，不把文件名、展位序号或带编号的标题送进生图模型。复用旧提示词时，删去要求添加或保留编号铭牌的描述。

- 依据当前人物、角色、藏品与具体影片的关系核查片名、年份、演员版本和续集。仅同款车偶然出镜或演员参演过其他作品，不足以建立关联。确无关联则不挂电影海报，也不留空框。
- 有关联必须先查片方、发行方或可靠海报档案，保存对应官方原版海报或来源链接。逐张核对主视觉、人物、片名拼写、字体和版式。找不到可靠原版要标记待核实，不得当作没有关联或用臆造海报交付。
- 生图时直接在可见墙面挂好指定海报。画框材质、尺寸和悬挂高度符合室内设计，边线顺应墙面透视，画框有接触阴影，玻璃微反光、环境色温、景深与胶片颗粒匹配，主视觉及片名清楚无遮挡。禁止漂浮贴图、空框或强反光。若生成有误，用核实过的原版局部修正并重新比对，保留原图；无法修正则标记未通过。
- 根据人物经历、职业、兴趣或角色剧情挑选有辨识度的实物，明确摆在书架、壁柜或工作台的哪个位置。海报和主藏品之外必须有这些物件。避免通用摆件堆砌。遮住人物与主藏品后，仍应能从空间与物件区分每间房。

## 视觉约定

- 9:16 电影级写实摄影，一个完整场景。真实成年演员位于展示台后，面向镜头，穿得体日常服装；前景藏品承担电影角色、载具、建筑或道具造型。演员不是角色扮演者，除非当次另有要求。
- 以胡桃木展台、相近机位、焦段和曝光衔接各房间。每间按人物独立安排空间布局、建筑细节、材质、主色、环境光源与陈列方式，不能只换颜色或海报。采用电影级分层布光、自然肤色、细腻 35mm 胶片颗粒、柔和高光过渡与有细节的暗部，避免塑料皮肤、过度锐化和粗噪点。
- 一个独立、完整、可辨识的桌面藏品及底座。角色雕像通常约 1:4；汽车、建筑和巨大生物用合理微缩比例，不强行套用 1:4。
- 底座正面和边缘只呈现自然材质，不加编号牌、刻号或留空的金属铭牌。展台、墙面、展签及四角也不放出场序号。只排除人为排序标记，保留原作中的赛车车号、球衣号码、道具型号和海报原有数字。
- 真人脸部和藏品都清晰。保留底座、四肢、尾巴、车轮、建筑尖顶等完整轮廓，下方台面留后期水印位置。
- 不新增第二个人、重复肢体、额外前景藏品、叠加标题、外加 Logo 或水印。品牌标识在剪辑阶段叠加。

## 独立英文提示词骨架

每张完整展开，不写“same room as previous image”或依赖上一轮上下文。

```text
Create one standalone, photorealistic exact 9:16 portrait cinematic photograph, composed edge to edge on 35mm film with fine organic grain, motivated layered lighting, gentle highlight roll-off and rich shadow detail. A real adult [ACTOR, APPEARANCE, HAIR] stands behind a dark walnut display table, wearing [CONTEMPORARY CLOTHING], facing the camera with [EXPRESSION AND HAND POSITION].

On the table is exactly one complete [COLLECTIBLE TYPE] depicting [IDENTIFIABLE DESIGN DETAILS], at a believable tabletop scale, on [BASE]. It is a physical [RESIN / DIE-CAST / MINIATURE ARCHITECTURAL MODEL / PROP REPLICA], with convincing small-scale material detail. It is separate from the real person and is not alive. Keep the entire object, its base and all extremities within frame.

Keep the front and rim of the display base plain, with uninterrupted material and no plaque, engraving or sticker. Do not show any sequence number, room index, numbered exhibit label or corner badge anywhere in the photograph. Preserve authentic numbers that belong to the subject or original artwork, including racing numbers, model designations and poster dates.

Design a distinctive [PERSON-SPECIFIC ROOM, ARCHITECTURE, MATERIALS, COLOR PALETTE, PRACTICAL LIGHTS]. Place [MEANINGFUL PERSONAL OBJECTS AND THEIR EXACT LOCATIONS] in the background. [POSTER INSTRUCTION] [CONSISTENT CAMERA HEIGHT, LENS, FRAMING]. Natural skin texture, realistic fabric, wood, glass and resin. Stable soft warm lighting and neutral, consistent skin tones. A believable photographed location.

Exactly one real person, one foreground collectible and one base. No duplicate people or limbs, no extra foreground objects, no cropped extremities, no added captions, graphic overlays or watermark. Preserve authentic printed artwork and lettering on physical objects. No split layout or collage.
```

必须将 [POSTER INSTRUCTION] 替换为适用的一条，并填实全部占位符。

- 有关联电影：Hang the verified official theatrical poster for [TITLE, YEAR, EDITION, EXACT KEY ART AND TYPOGRAPHY] on [VISIBLE WALL], fully legible, in a [MATERIAL] frame aligned with wall perspective. Match the room’s scale, contact shadows, ambient light, subtle glass reflections, focus and film grain.
- 无关联电影：No movie posters or empty frames on the walls.

写出藏品的准确造型、比例和底座，不把仅有名字的骨架直接提交。区分静态建筑、实体道具、树脂生物和汽车模型，避免生成活物或等身人物。

局部修图、扩景和重绘也要保留上述无序号约束。若参考图含旧的出场编号，明确要求去掉编号及其附加铭牌，补全原材质，不要笼统要求保留全部文字或铭牌。

## 执行与检查

保存实际提示词、参数、成功/失败状态和路径。一展位一条请求；输出放入项目 `images/`，不只留临时目录。

- 优先指定原生 9:16（如 1080×1920）。读取每张图的实际像素，宽 × 16 必须等于高 × 9。原图不合格时保留在 originals/，通过自然扩景、重新构图或不损失重要内容的等比裁切修正。禁止拉伸、黑边、虚化填边或镜像补边。重新核验后才可放入 images/、画廊或视频流程。画廊脚本使用 Pillow 复核尺寸。
- 逐张放大核对人物、服装、手部、藏品造型、底座、人物物件、电影光影与胶片颗粒。有电影则对照官方海报检查内容与挂墙效果，无电影则检查无误挂。再用总览检查各房间是否有独立特色、构图与曝光是否连贯。任一项不合格先修正再验收。
- 检查文件名前缀与出场顺序一致。放大检查底座正面、边缘、桌面、墙面、展签及四角，再检查总览图和缩略图。若发现人为添加的出场序号，修正后复检。例外仅限用户明确保留的旧图。以赛车为例，文件可叫 `08-lewis-hamilton.png`，底座不出现 `08`，车身保留真实车号 `44`。

只修明确缺陷，保留旧版本与失败提示词。内容拒绝不通过换名、隐藏真实意图或换服务规避。
