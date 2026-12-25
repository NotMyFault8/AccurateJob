# 公司名录扩充报告（AJ-202、AJ-209、AJ-214、AJ-216 复查）

- 对象：`company-directory.csv`，分支 `copilot/company-directory`，基线 `d4f9d36`（619 家，直链 401）
- 日期：2026-12-25（UTC）
- 计数方法：脚本从 CSV 逐行统计；直链用 `src/accuratejob/ats.py` 的 `board_from_url` 逐条识别
- `docs/directory-freeze-report.md` 是基线之前的冻结快照，其中数字不随本次扩充更新

## 1. 总数

| 类别 | 基线 | 当前 |
|---|---:|---:|
| 直链（解析器可识别） | 401 | 1480 |
| 不支持 | 217 | 228 |
| 待验证（MEC、Bolt） | 1 | 2 |
| **合计** | **619** | **1710** |

1480 条直链对应 1478 个独立职位板；共用同一板的是：Danaher、Beckman Coulter；Fivetran、dbt Labs。

| ATS | 直链家数 | 本次新增 |
|---|---:|---:|
| Greenhouse | 713 | 601 |
| Ashby | 402 | 319 |
| Lever | 178 | 137 |
| Workday | 127 | 1 |
| Workable | 39 | 31 |
| BambooHR | 21 | 0 |
| **合计** | **1480** | **1089** |

AJ-214 把 RouteThis（AJ-202）和 LumApps（AJ-209）改为不支持，它们不再计入本节的新增，但仍在 CSV 里：619 + 1089 + 2 = 1710。

| 批次 | 新增 | 大 | 中 | 小 | 有加拿大职位 | 总部或主要业务在加拿大 |
|---|---:|---:|---:|---:|---:|---:|
| AJ-202 | 612 | 33 | 207 | 372 | 176 | 38 |
| AJ-209 | 477 | 13 | 164 | 300 | 164 | 75 |

## 2. 核验方法与限度

每家新增公司都满足：公开职位 API 返回 200、当前至少有 1 个职位、至少 1 个职位在加拿大或美国、`robots.txt` 允许、职位正文或板名能对上公司身份。不满足的不收。AJ-209 另外剔除了加美职位占比低于 5% 的板。

- **职位数**是查询当时的数，会变动；逐家的时间和数字见第 7 节。
- **robots.txt**：`boards-api.greenhouse.io`、`job-boards.greenhouse.io`、`api.lever.co`、`apply.workable.com`、`jobs.ashbyhq.com`、`myview.wd3.myworkdayjobs.com` 均允许所用路径。`api.ashbyhq.com/robots.txt` 返回 401，没有可读的规则，按 RFC 9309 视为未限制。`jobs.lever.co` 在本环境未放行，没有核对它的 robots；程序实际请求的是 `api.lever.co`。
- **身份依据是 ATS 上的职位正文和板名**，没有逐家打开公司官网，因为官网域名大多未放行。
- **规模和地区**：规模按公开印象估计（大约 5000 人以上为大，500 人以下为小），没有逐家查证人数；地区中的“加拿大招聘”来自查询时的职位地点。

## 3. 同名与共板

下列新增行有同名公司或共用板，已在 CSV 的 `confidence` 列注明。

| 公司 | 职位板 | 说明 |
|---|---|---|
| Flexiti | `greenhouse:flexiti` | 隶属Questrade Financial Group，独立板 |
| Wattpad | `lever:wattpad` | 板内职位为WEBTOON Productions，与母公司WEBTOON共板 |
| Mosaic（交易建模） | `ashby:mosaic` | 同名：非肥料公司The Mosaic Company |
| Archer Aviation | `greenhouse:archer56` | 同名：greenhouse:archer属兽医诊所 |
| Sonder（AI 实验室） | `ashby:sonder` | 同名：非已停业的住宿公司Sonder |
| Intercom（Fin） | `greenhouse:intercom` | 板名现为Fin，与Intercom共板 |
| Circle.so | `ashby:circle` | 同名：非稳定币公司Circle |
| Runway（财务规划） | `ashby:runway` | 同名：非视频AI公司Runway |
| Watershed | `ashby:watershed` | 同名：greenhouse:watershed属Watershed Informatics |
| Motive | `greenhouse:gomotive` | 同名：greenhouse:motive属创意代理公司 |
| Fictiv（MISUMI Americas） | `greenhouse:fictiv` | 正文署名MISUMI Americas，两品牌共板 |
| Co–Star | `greenhouse:costar` | 同名：非房产数据公司CoStar Group |
| Flex（租金支付） | `greenhouse:flex` | 同名：另有ashby:flex属另一家公司 |
| PlayStation | `greenhouse:sonyinteractiveentertainmentglobal` | 板名PlayStation Global |
| Learneo（Course Hero） | `greenhouse:learneo` | Course Hero母公司，旗下品牌共板 |
| DISCO（法律科技） | `greenhouse:disco` | 同名：另有ashby:disco属另一家公司 |
| Flex（企业金融） | `ashby:flex` | 同名：另有greenhouse:flex属另一家公司 |
| Range Group | `greenhouse:range` | 同名：另有ashby:range属另一家公司 |
| Extend（延保） | `greenhouse:extend` | 同名：另有ashby:extend属另一家公司 |
| Disco（客户教育） | `ashby:disco` | 同名：另有greenhouse:disco属另一家公司 |
| Range（财富管理） | `ashby:range` | 同名：另有greenhouse:range属另一家公司 |
| Diligent Corporation | `greenhouse:diligentcorporation` | 同名：greenhouse:diligent属废弃物公司 |
| Extend（文档处理） | `ashby:extend` | 同名：另有greenhouse:extend属另一家公司 |
| Shannex | `greenhouse:shannexcorporate` | 与Parkland Retirement Living同集团，独立板 |
| Parkland Retirement Living | `greenhouse:parklandretirementcareers` | 与Shannex同集团，独立板 |
| AutoTrader.ca | `greenhouse:autotradercanada` | AutoSync、Dealertrack Canada等品牌共板 |
| DataHub（Acryl Data） | `greenhouse:acryldata` | 板名现为DataHub |
| Nooks（涉密设施） | `greenhouse:nooks` | 同名：非销售软件公司Nooks |
| Fleet Data Centers | `greenhouse:fleet` | 同名：非设备管理软件公司Fleet |
| Arcadia（医疗数据） | `lever:arcadia` | 同名：非能源平台Arcadia |
| Sentra（企业记忆 AI） | `ashby:sentra` | 同名：非数据安全公司Sentra |
| Aura Frames | `greenhouse:aura` | 同名：另有greenhouse:aura798属身份安全公司Aura |
| Aura（身份安全） | `greenhouse:aura798` | 同名：另有greenhouse:aura属Aura Frames |
| CUBE（监管科技） | `ashby:cube` | 同名：非数据分析公司Cube Dev |
| Nooks | `ashby:nooks` | 同名：另有greenhouse:nooks属另一公司 |
| Forward（嵌入式支付） | `greenhouse:forward` | 同名：非Forward Networks |
| Forward Networks | `greenhouse:forwardnetworks` | 同名：greenhouse:forward属嵌入式支付公司 |
| Magnolia | `greenhouse:magnolia` | 德州Waco家居零售（Chip & Joanna Gaines），非CMS公司Magnolia |
| Matic | `greenhouse:matic` | 同名：为保险平台，非扫地机器人公司Matic |
| Orchard（房产） | `greenhouse:orchard` | 得州房产交易平台，非其他同名公司 |
| RADAR（零售RFID） | `greenhouse:radar` | 同名：为零售RFID公司，非定位平台Radar |
| Rightway | `greenhouse:rightwayhealthcare` | 同名：greenhouse:rightway属车库门公司 |
| Kraken（能源软件） | `ashby:krakentech` | 同名：Octopus系能源软件公司，非加密货币交易所Kraken |
| Zola | `greenhouse:zola` | 婚礼电商，非能源公司 |
| Orchard（农业AI） | `ashby:orchard` | 同名：另有greenhouse:orchard属房产公司 |
| Osmo | `ashby:osmo` | 同名：气味AI公司，非教具品牌Osmo |
| Radar | `ashby:radar` | 同名：定位平台Radar；greenhouse:radar属零售RFID公司 |
| Rain | `ashby:rain` | 同名：稳定币支付公司 |
| Stream | `ashby:stream` | 同名：getstream.io聊天API公司 |
| Resilience（网络保险） | `greenhouse:resilience` | 同名：非生物制药公司Resilience |
| Artera（癌症诊断AI） | `lever:artera` | 同名：非患者沟通平台Artera |
| Momentum Financial Services Group | `greenhouse:momentumfinancialservicesgroup` | Money Mart母公司，与greenhouse:moneymart为不同板 |
| DoorDash Canada | `greenhouse:doordashcanada` | DoorDash加拿大专板，与DoorDash总板分开 |
| Connor, Clark & Lunn Private Capital | `greenhouse:pcm` | 板名缩写pcm，公司为CC&L私人资本 |
| Go RH | `lever:gorh` | 招聘代理，职位多为代客户招聘 |
| Syntronic | `lever:syntronic` | 正文为空，身份依据板名、职位与Kanata地点 |
| Evolv Technology | `workable:evolv-technology` | 安检设备公司，美国职位为主 |
| LOCAL Public Eatery | `workable:local-490` | JOEY集团旗下，与joey-restaurants-1为不同板 |
| Valsoft | `workable:valsoft-corp` | Valsoft集团多家子公司共用此板 |
| Pacific Energy Canada | `workable:woodfibre-management-limited` | 板地址为woodfibre-management-limited |
| Choice Properties REIT | `workday:https://myview.wd3.myworkdayjobs.com/choice_properties_reit` | 与 Loblaw、Holt Renfrew 等共用 `myview` 租户，职位板独立 |

下列职位板核对后不采用。

| 职位板 | 原因 |
|---|---|
| `greenhouse:diligent` | Diligent Services（废弃物公司）占用同名板，非 Diligent Corporation |
| `ashby:longview` | Longview Philanthropy 占用，非 Long View Systems |
| `greenhouse:talent` | Slice Talent Community 占用，非 Talent.com |
| `ashby:fig` | 仅有示例职位，身份不明 |
| `ashby:skip` | 动力服装公司 Skip 占用，非 SkipTheDishes |
| `greenhouse:archer` | Archer Veterinary Clinic 占用，非 Archer Aviation |
| `greenhouse:bird` | 正文未写明公司，身份不明 |
| `greenhouse:remote` | General Assembly Remote Jobs 占用，非 Remote.com |
| `greenhouse:current` | 与 current81 同名，正文未证实属 Current（金融科技） |
| `greenhouse:apex` | Apex Eye（眼科）占用，非 Apex 航天 |
| `greenhouse:palmetto` | Palmetto Animal Hospital 占用，非 Palmetto（太阳能） |
| `greenhouse:watershed` | Watershed Informatics 占用，非 Watershed（碳管理） |
| `ashby:magic` | 正文指向餐饮合作业务，非 Magic（AI 编程） |
| `lever:ribbon` | 正文未写明公司，非 Ribbon Communications |
| `greenhouse:wise` | Horace Mann 的 Wise Worksite Field Sales 占用，非 Wise（汇款） |
| `greenhouse:motive` | Motive 创意代理公司占用，非 Motive（车队管理） |
| `greenhouse:sunnova` | 公司 2025 年破产，残留 2 个旧职位 |
| `ashby:guild` | 与 greenhouse:guild 重复，正文无公司信息 |
| `greenhouse:mavenclinic` | 与 ashby:maven-clinic 重复 |
| `greenhouse:atbay` | 第二块板（At-Bay #2），采用主板 atbayjobs |
| `greenhouse:consensys` | 板名为 MetaMask，采用 ashby:consensys |
| `greenhouse:upboundext` | 与 greenhouse:upbound 同属 Upbound 的第二块板，采用主板 |
| `ashby:indigo` | 正文未写明业务，未证实属 Indigo Ag |
| `lever:patch` | 正文为空，身份不明 |
| `greenhouse:rightway` | 实为 Right Way Garage Doors，与医疗导航公司 Rightway 同名，采用 greenhouse:rightwayhealthcare |
| `greenhouse:autotrader` | 英国 Auto Trader，样本几乎全在英国，与 AutoTrader.ca 无关 |
| `greenhouse:broadway` | 实为 Broadway Veterinary Clinic，不是查询目标 |
| `lever:tsmg` | 数千条各国临时数据采集岗位，正文未写明公司身份 |
| `ashby:signalfire` | 风投人才网络，不是具体职位 |
| `ashby:8vc` | 岗位为第三方 MeritFirst 测评入口，不是公司自有职位 |
| `ashby:roadrunner` | 正文未写明业务，身份不明 |
| `ashby:conquest` | 实为一家 AI 模型研发公司，不是查询目标 Conquest Planning |
| `greenhouse:aylo` | 成人娱乐行业，留给名录所有者决定，未自动纳入 |
| `greenhouse:tcs` | 实为英国 Thornbury Community Services，不是 Tata Consultancy Services |
| `greenhouse:galaxy` | 实为 Galaxy Integrated Technologies（安防集成），不是查询目标 |
| `greenhouse:mthree` | mthree 的第二块板，采用加拿大岗位更多的 greenhouse:mthreerecruitingportal |
| `ashby:garage` | 正文未写明业务，身份未证实 |
| `greenhouse:bold` | 旧金山的同名公司 Bold，不是温尼伯的 Bold Commerce |
| `lever:mulberry` | 实为英国时装品牌 Mulberry，不是查询目标 |
| `lever:octoenergy` | 162 个职位中美国仅 1 个，其余在英国与欧洲，不符合加/美范围 |
| `lever:linkedin` | 实为测试板（职位名如“jobReq 3 - public”，正文为空），不是 LinkedIn 官方招聘 |
| `lever:planned` | 实为 Planned Parenthood of the Pacific Southwest，不是蒙特利尔的 Planned |
| `lever:oliverwyman` | 正文是一家软件初创公司的岗位，没有证据属于 Oliver Wyman |
| `lever:farfetch` | 51 个职位中美国仅 2 个、加拿大为 0，不符合加/美范围 |
| `greenhouse:onrunning` | 92 个职位中美国仅 2 个、加拿大为 0，且样本正文为空 |
| `greenhouse:sumup` | 311 个职位中加美仅 5 个，不符合加/美范围 |
| `ashby:thoughtworks` | 45 个职位中美国仅 1 个、加拿大为 0，不符合加/美范围 |
| `lever:rws` | TrainAI 众包录音与标注任务板，不是常规职位 |
| `lever:bloom` | 职位多为代其他品牌招聘，雇主不是板主本身 |

## 4. 受阻：Workday 新域名未放行

Workday 每家公司一个子域名。以下 52 家的官方板地址来自网页搜索，对应 52 个域名；本环境的网络策略没有放行，所以**没有核验 robots.txt 和职位接口，也没有写入 CSV**。放行申请每次最多 20 个：第一批 20 个被环境服务拒绝，原因未给出；其余 32 个没有提交。按派单不再重试。

放行后可直接从这份清单继续。

| 公司 | 规模 | 地区 | 搜索到的官方板 |
|---|---|---|---|
| Saputo | 大 | 加拿大（魁北克省）/全球 | <https://saputo.wd5.myworkdayjobs.com/Saputo_External_Careers> |
| AgeCare | 大 | 加拿大 | <https://agecare.wd10.myworkdayjobs.com/AgeCare_Careers_External> |
| TC Energy | 大 | 加拿大/美国 | <https://tcenergy.wd3.myworkdayjobs.com/CAREER_SITE_TC> |
| OSFI | 中 | 加拿大 | <https://osfibsif.wd10.myworkdayjobs.com/OSFI> |
| CAAT Pension Plan | 中 | 加拿大（安大略省） | <https://caatpension.wd10.myworkdayjobs.com/Careers> |
| UBC | 大 | 加拿大（不列颠哥伦比亚省） | <https://ubc.wd10.myworkdayjobs.com/ubcstaffjobs> |
| Cenovus Energy | 大 | 加拿大 | <https://cenovus.wd3.myworkdayjobs.com/careers> |
| Keyera | 中 | 加拿大 | <https://keyera.wd3.myworkdayjobs.com/Keyera_Careers> |
| Raymond Chabot Grant Thornton | 大 | 加拿大（魁北克省） | <https://rcgt.wd3.myworkdayjobs.com/External> |
| Fonds de solidarité FTQ | 中 | 加拿大（魁北克省） | <https://fondsftq.wd10.myworkdayjobs.com/sitecarriere_externe> |
| BDC | 大 | 加拿大 | <https://bdc.wd10.myworkdayjobs.com/BDC_Careers> |
| CDPQ Infra | 小 | 加拿大（魁北克省） | <https://cdpqfiliales.wd10.myworkdayjobs.com/CDPQ-Infra> |
| BDO Canada | 大 | 加拿大 | <https://bdo.wd3.myworkdayjobs.com/BDO> |
| NAV CANADA | 大 | 加拿大 | <https://navcanada.wd10.myworkdayjobs.com/NAV_Careers> |
| BCAA | 中 | 加拿大（不列颠哥伦比亚省） | <https://bcaa.wd3.myworkdayjobs.com/bcaacareers> |
| IKO | 大 | 加拿大/美国 | <https://iko.wd3.myworkdayjobs.com/IKO_Careers> |
| Finning | 大 | 加拿大/全球 | <https://finning.wd3.myworkdayjobs.com/External> |
| SNDL | 中 | 加拿大 | <https://sundial.wd10.myworkdayjobs.com/sndl_careers> |
| Scarborough Health Network | 大 | 加拿大（安大略省） | <https://shn.wd10.myworkdayjobs.com/SHN_External_Career_Site> |
| Southlake Health | 大 | 加拿大（安大略省） | <https://southlake.wd10.myworkdayjobs.com/Southlake> |
| Colliers | 大 | 加拿大/全球 | <https://colliers.wd3.myworkdayjobs.com/Colliers-External-Career-Site> |
| Onni Group | 中 | 加拿大/美国 | <https://onni.wd10.myworkdayjobs.com/Onni_External_Careers> |
| SSR Mining | 中 | 加拿大/美国 | <https://ssrmining.wd108.myworkdayjobs.com/SSR_Mining_Careers> |
| CAE | 大 | 加拿大/全球 | <https://cae.wd3.myworkdayjobs.com/career> |
| Bruce Power | 大 | 加拿大（安大略省） | <https://brucepower.wd3.myworkdayjobs.com/BrucePower> |
| Capital Power | 中 | 加拿大/美国 | <https://capitalpower.wd10.myworkdayjobs.com/External> |
| Borden Ladner Gervais (BLG) | 中 | 加拿大 | <https://blgllp.wd10.myworkdayjobs.com/BLG-External> |
| AIMCo | 中 | 加拿大（阿尔伯塔省） | <https://aimco.wd10.myworkdayjobs.com/AIMCoCareers> |
| Access Credit Union | 中 | 加拿大 | <https://accesscu.wd3.myworkdayjobs.com/Access_Careers> |
| Best Buy Canada | 大 | 加拿大 | <https://bestbuycanada.wd3.myworkdayjobs.com/BestBuyCA_Career> |
| Simons | 大 | 加拿大 | <https://simons.wd10.myworkdayjobs.com/Simons_Site> |
| Harry Rosen | 中 | 加拿大 | <https://harry.wd3.myworkdayjobs.com/HRI> |
| Autodesk | 大 | 美国/加拿大/全球 | <https://autodesk.wd1.myworkdayjobs.com/Ext> |
| TMX Group | 中 | 加拿大 | <https://tmx.wd3.myworkdayjobs.com/TMX_Careers> |
| Maple Leaf Sports & Entertainment (MLSE) | 中 | 加拿大（安大略省） | <https://mlse.wd3.myworkdayjobs.com/MLSE> |
| University of Waterloo | 大 | 加拿大（安大略省） | <https://uwaterloo.wd3.myworkdayjobs.com/uw_careers> |
| CHEO | 中 | 加拿大（安大略省） | <https://cheo.wd10.myworkdayjobs.com/External_Site> |
| Ontario Health | 中 | 加拿大（安大略省） | <https://oh.wd3.myworkdayjobs.com/OH> |
| St. Joseph's Healthcare Hamilton | 大 | 加拿大（安大略省） | <https://stjoes.wd10.myworkdayjobs.com/STJOESHAM> |
| ParaMed (Extendicare) | 大 | 加拿大 | <https://extendicare.wd10.myworkdayjobs.com/Paramed2023> |
| University of Ottawa | 大 | 加拿大（安大略省） | <https://uottawa.wd3.myworkdayjobs.com/uOttawa_External_Career_Site> |
| Oak Valley Health | 中 | 加拿大（安大略省） | <https://oakvalleyhealth.wd10.myworkdayjobs.com/OakValleyHealth> |
| PSP Investments | 中 | 加拿大/全球 | <https://investpsp.wd3.myworkdayjobs.com/psp_careers> |
| OPTrust | 小 | 加拿大（安大略省）/全球 | <https://optrust.wd3.myworkdayjobs.com/OPTrust> |
| Toyota Canada | 大 | 加拿大 | <https://toyota.wd5.myworkdayjobs.com/toyota_ca> |
| FCT | 中 | 加拿大 | <https://firstam.wd1.myworkdayjobs.com/fctcareers> |
| Kruger Products | 中 | 加拿大 | <https://kruger.wd10.myworkdayjobs.com/Kruger_Products> |
| Richardson International | 中 | 加拿大 | <https://richardson.wd3.myworkdayjobs.com/Richardson_Our_Careers> |
| LCBO | 大 | 加拿大（安大略省） | <https://lcbo.wd3.myworkdayjobs.com/LCBOCareerSite> |
| Farm Credit Canada | 中 | 加拿大 | <https://fccfac.wd3.myworkdayjobs.com/careers-carrieres> |
| Fairstone Bank | 中 | 加拿大 | <https://fairstone.wd3.myworkdayjobs.com/FairstoneCareers> |
| Cogeco | 大 | 加拿大/美国 | <https://cogeco.wd3.myworkdayjobs.com/Cogeco_Careers> |

## 5. 已撤下：SmartRecruiters（AJ-214）

`api.smartrecruiters.com/robots.txt` 只对 `LinkedInBot` 开放 `/v1/companies/`，对其他访问者写的是 `Disallow: /`。项目负责人已决定撤下。基线里的 9 行保留公司，`ats` 改为“其他”，网址改为官方招聘页，不再算直链；与 PR #3 分支的处理一致。

| 公司 | 撤下的职位板 | 现网址 |
|---|---|---|
| Indigo | `smartrecruiters:IndigoBooksMusic` | <https://www.indigo.ca/pages/careers> |
| AbbVie | `smartrecruiters:AbbVie` | <https://careers.abbvie.com/> |
| Intuitive Surgical | `smartrecruiters:Intuitive` | <https://careers.intuitive.com/en/jobs/> |
| Aecon | `smartrecruiters:AeconConstructionGroupInc` | <https://jobs.aecon.com/> |
| AECOM | `smartrecruiters:AECOM2` | <https://aecom.jobs/> |
| Northwestern Medicine | `smartrecruiters:NorthwesternMedicine` | <https://jobs.nm.org/search-jobs> |
| Reitmans Canada | `smartrecruiters:ReitmansCanadaLteLtd` | <https://www.reitmanscanadalimited.com/working-at.aspx> |
| CIMA+ | `smartrecruiters:CIMA2` | <https://www.cima.ca/en/careers/> |
| Assent | `smartrecruiters:Assent` | <https://www.assent.com/> |

## 6. 基线旧行复查与更正

### 6.1 Greenhouse、Ashby、Lever（AJ-209）

基线里共 237 条，逐条读了一份职位正文来核对身份。6 行认错了公司或地区，已改正。

| 原公司名 | 现公司名 | 更正内容 |
|---|---|---|
| Lightspeed | Lightspeed Commerce | 原链接 `ashby:lightspeed` 属于伊利诺伊州建筑机器人公司 LightSpeed Build Technologies；改为 Lightspeed Commerce 的 `ashby:lightspeedhq` |
| Solace | Solace（医疗导航） | 该板是美国医疗导航公司，不是渥太华的软件公司 Solace；名称和地区改正，未找到后者的职位板 |
| Nomic AI | Nomic Bio | 该板正文是生物检测公司，职位在蒙特利尔和波士顿；名称和地区改正 |
| Clara | Clara | 拉美企业金融公司，职位在墨西哥、巴西、哥伦比亚等地；地区改正 |
| Fable | Fable Security | 该板是美国安全公司，不是加拿大无障碍测试公司 Fable；名称和地区改正，未找到后者的职位板 |
| Ritual | Ritual（加密AI） | 该板是加密与 AI 公司，不是多伦多订餐应用 Ritual；名称和地区改正，未找到后者的职位板 |

### 6.2 Workday、BambooHR、Workable（AJ-214）

查到职位内容的行里，没有认错公司的。核对深度不同，分开列出。

| ATS | 旧行 | 核对方式 | 家数 |
|---|---:|---|---:|
| Workable | 8 | 官方 API 的账号名与职位内容（BlueDot 当前 0 职位，只核对了账号名） | 8 |
| BambooHR | 21 | 公司官网直接链接或嵌入该板；其中 Sprott、GitKraken、Kobalt.io、Nymi 这次又读了职位正文 | 11 |
| BambooHR | | 第三方招聘信息指向该公司使用 BambooHR：Rally Assets、AVNAN、Critical Environment Technologies、Xradar、Flare | 5 |
| BambooHR | | **没有复核到**，只能按租户名对应，见下表 | 5 |
| Workday | 126 | 板上职位内容属于该公司（Walmart 读接口，其余为网页检索收录的该板职位） | 43 |
| Workday | | 第三方职位的申请链接指向该租户：Caterpillar | 1 |
| Workday | | 只按租户名或站点名与公司名对应，没有再读职位内容 | 82 |

- **Workday 接口没有逐家实测**。直接访问的 11 家里有 9 家返回人机验证（HTTP 429），随即停止，没有绕过。所以这些行的 robots.txt 和职位数没有更新，仍是以前核验时的结果。优先检索的是租户缩写看不出公司的行（如 `hcmportal`、`mymoose`、`ghr`、`gh`）。
- 只按名称对应的 82 家：TD、CIBC、Manulife、Capital One、Canadian Tire、The Home Depot、Boeing、NVIDIA、U.S. Bank、BlackRock、State Street、Allstate、Travelers、AIG、PayPal、Mastercard、Visa、OMERS、Adobe、Salesforce、Intel、Palo Alto Networks、CrowdStrike、Red Hat、Aritzia、Unilever、General Mills、Kimberly-Clark、Cineplex、The Cigna Group、Humana、Centene、Pfizer、Amgen、Gilead Sciences、Regeneron、Novartis、Roche、Medtronic、Stryker、Abbott、Jabil、Suncor、ConocoPhillips、Accenture、FedEx、AstraZeneca、Eli Lilly、Bristol Myers Squibb、Sanofi、Johnson & Johnson、GSK、Bayer、Takeda、Illumina、Danaher、ResMed、Philips、Insulet Corporation、Alcon、Labcorp、Beckman Coulter、Mass General Brigham、Banner Health、St. Jude Children's Research Hospital、Desjardins、Intact Financial、Beneva、T. Rowe Price、Invesco、Vanguard、Giant Tiger、Pet Valu、Canada Goose、Broadcom、HP Inc.、Workday、Northland Power、Comcast、EllisDon、Ledcor、Ryder。
- 第 4 节的 52 个受阻域名没有重试。

需要注意的行，已写进 CSV 的 `confidence` 列：

| 公司 | 说明 |
|---|---|
| Encepta | 只能按租户名对应 |
| GVF Group | 只能按租户名对应 |
| Canadian Strategic Missions | 只能按租户名对应 |
| NorthStar Earth & Space | 只能按租户名对应 |
| Convverge | 只能按租户名对应 |
| Flare | `flare` 是通用词，有同名风险。AJ-216 更新：第三方招聘站 freehire.me 把蒙特利尔网络安全公司 Flare 的多条职位标为 BambooHR 来源，间接支持；域名未放行，没有直接复核 |
| Citigroup | AJ-216 更新：应未停更。据第三方汇总，2026 年（含 11、12 月）发布的 Citi 职位仍链接到 `citi.wd5` 租户，之前搜到的旧职位更可能是搜索收录滞后。当前职位数没有实测，因为 Workday 返回人机验证 |
| AltaGas | 板上含子公司 WGL、SEMCO 的职位 |
| Pure Storage | Greenhouse 板名现为 Everpure |

### 6.3 当前没有职位的行（AJ-214）

查询时间 2026-12-25 21:00（UTC）左右，接口都返回 200、0 个职位。

| 公司 | 结论 | 依据 |
|---|---|---|
| Ada | 身份相符，保留直链 | 板内公司介绍为Ada（AI客服） |
| BenchSci | 身份相符，保留直链 | Ashby账号登记的官网为benchsci.com |
| ZayZoon | 身份相符，保留直链 | 检索到的该板历史职位属ZayZoon |
| Prodigy Education | 身份相符，保留直链 | 检索到的该板历史职位属Prodigy Education |
| BlueDot | 账号名相符，保留直链 | 账号名为 BlueDot Inc，板上没有正文可进一步核对 |
| Bolt | 无法证明，撤下直链，改为待验证 | 见 6.4 |

BambooHR 的 FISPAN、FundThrough、CarbonCure 在基线里也标为 0 职位；它们的域名未放行，这次没有重查职位数。

### 6.4 AJ-214 更正

| 公司 | 更正内容 |
|---|---|
| RouteThis | 旧板 `ashby:highlightta` 属于代招公司 HighlightTA，混有 Certn、Neon One 等公司的职位，27 个中只有 3 个是 RouteThis。撤下直链，改列官网招聘页。这行由 AJ-202 加入 |
| Bolt | 旧板 `ashby:bolt` 只有公司名 “Bolt”，没有填官网，0 个职位，也检索不到该板的历史职位，无法证明属于支付公司 Bolt。改为待验证，网址改为官网招聘页 |
| LumApps | 旧板 `lever:lumapps` 的 3 个职位是 Lever 的模板文案（正文写的是 “Lever is looking for…”），不是真实招聘。撤下直链，改列官方招聘站。这行由 AJ-209 加入 |

这两类错误（代招公司的板、模板板）之前没有专门查，所以对全名录补了一次检查，除上面三家外没有新的问题：

- Ashby 全部 404 个板：核对账号登记的公司名和官网。账号页打不开的 6 家（PostHog、Expensify、Saronic、Form Energy、Lemonade、Skyflow）改看职位正文，均相符。
- Greenhouse 全部 713 个板：核对板名。
- Lever 全部 179 个板：每家最多取 40 个职位，看正文是否提到该公司。
- Workable 全部 39 个板：核对账号名。其中 11 个在 AJ-214 时因限流（HTTP 429）没有核对，AJ-216 已补查，见 6.5。
- Greenhouse 和 Ashby 中的基线行，以及职位不超过 6 个的新增行，共 392 家：另外检查了职位正文是否提到公司名。

### 6.5 AJ-216 续查

- **Flare、Citigroup**：结论见 6.2 的表，两条直链都保留。
- **BambooHR 6 家**（Flare、Encepta、GVF Group、Canadian Strategic Missions、NorthStar Earth & Space、Convverge）：域名仍未放行，每个域名只试了一次连接，保持标注。
- **Workable 11 家**：账号名和职位正文都属于该公司，没有代招板或模板板。补查途中又遇到 4 次 HTTP 429：响应的 `Retry-After` 是 0，其中前 3 次脚本因此没有停顿就请求了下一家，之后改为固定等 120 秒再补查。

| 公司 | 职位板 | 账号名 | 职位数 | 正文提到公司名的职位 |
|---|---|---|---:|---:|
| AutoLeap | `workable:autoleap` | AutoLeap | 9 | 9 |
| Eminent Valet | `workable:eminent-valet` | Eminent Valet | 17 | 17 |
| Maple Reinders | `workable:maple-reinders` | Maple Reinders | 11 | 11 |
| MasTec Purnell | `workable:mastec-purnell` | MasTec Purnell Canada Inc. | 7 | 7 |
| Arnett & Burgess Energy Services | `workable:abpipeliners` | Arnett & Burgess Energy Services | 6 | 6 |
| DistillerSR | `workable:distillersr-inc` | DistillerSR Inc. | 1 | 1 |
| Futurpreneur | `workable:futurpreneur` | Futurpreneur | 6 | 6 |
| Victor Energy | `workable:victor-energy` | Victor Energy | 4 | 4 |
| Citylitics | `workable:citylitics` | Citylitics | 3 | 3 |
| Pacific Energy Canada | `workable:woodfibre-management-limited` | Pacific Energy Canada | 22 | 21 |
| Doman Building Materials | `workable:doman-building-materials` | Doman Building Materials Group Ltd | 19 | 19 |

## 7. 逐家结果

### AJ-202（612）

| 公司 | 职位板 | 查询时间（UTC） | 职位数 | 加拿大 | 美国 |
|---|---|---|---:|---:|---:|
| 1X Technologies | `ashby:1x` | 2026-12-25 20:20 | 143 | 0 | 143 |
| 2K | `greenhouse:2k` | 2026-12-25 20:21 | 68 | 18 | 39 |
| 2U | `greenhouse:2u` | 2026-12-25 20:20 | 6 | 0 | 3 |
| 6sense | `greenhouse:6sense` | 2026-12-25 20:20 | 33 | 0 | 24 |
| Abridge | `ashby:abridge` | 2026-12-25 20:20 | 37 | 0 | 37 |
| Acorns | `ashby:acorns` | 2026-12-25 20:20 | 8 | 0 | 8 |
| Adaptive Biotechnologies | `greenhouse:adaptivebiotechnologies` | 2026-12-25 20:21 | 26 | 0 | 7 |
| Adonis | `ashby:adonis` | 2026-12-25 20:21 | 8 | 0 | 8 |
| Agility Robotics | `greenhouse:agilityrobotics` | 2026-12-25 20:20 | 55 | 0 | 48 |
| Airbyte | `ashby:airbyte` | 2026-12-25 20:20 | 8 | 1 | 7 |
| Airtable | `greenhouse:airtable` | 2026-12-25 20:20 | 10 | 0 | 7 |
| Airwallex | `ashby:airwallex` | 2026-12-25 20:20 | 526 | 12 | 139 |
| Akasa | `ashby:akasa` | 2026-12-25 20:21 | 10 | 0 | 10 |
| Akuna Capital | `greenhouse:akunacapital` | 2026-12-25 20:20 | 31 | 0 | 20 |
| Alchemy | `ashby:alchemy` | 2026-12-25 20:20 | 14 | 0 | 12 |
| Aledade | `lever:aledade` | 2026-12-25 20:20 | 87 | 0 | 87 |
| Algolia | `greenhouse:algolia` | 2026-12-25 20:21 | 22 | 0 | 5 |
| Allen Control Systems | `ashby:allen-control-systems` | 2026-12-25 20:21 | 15 | 0 | 15 |
| Allen Institute for AI (Ai2) | `greenhouse:thealleninstitute` | 2026-12-25 20:21 | 21 | 0 | 21 |
| Altos Labs | `greenhouse:altoslabs` | 2026-12-25 20:21 | 12 | 0 | 11 |
| Altruist | `greenhouse:altruist` | 2026-12-25 20:21 | 49 | 0 | 48 |
| Ambience Healthcare | `ashby:ambiencehealthcare` | 2026-12-25 20:20 | 18 | 0 | 18 |
| Amplify | `ashby:amplify` | 2026-12-25 20:20 | 12 | 0 | 12 |
| Amplitude | `ashby:amplitude` | 2026-12-25 20:20 | 47 | 4 | 39 |
| Anaplan | `greenhouse:anaplan` | 2026-12-25 20:20 | 122 | 0 | 39 |
| Anduril Industries | `greenhouse:andurilindustries` | 2026-12-25 20:20 | 2649 | 0 | 2510 |
| Angi | `ashby:angi` | 2026-12-25 20:20 | 19 | 0 | 19 |
| Anterior | `ashby:anterior` | 2026-12-25 20:21 | 4 | 0 | 4 |
| Apollo.io | `ashby:apollo` | 2026-12-25 20:20 | 28 | 1 | 21 |
| AppFolio | `ashby:appfolio` | 2026-12-25 20:20 | 37 | 0 | 37 |
| AppLovin | `greenhouse:applovin` | 2026-12-25 20:21 | 34 | 1 | 24 |
| Apptronik | `greenhouse:apptronik` | 2026-12-25 20:20 | 84 | 0 | 84 |
| Aptos Labs | `greenhouse:aptoslabs` | 2026-12-25 20:20 | 7 | 0 | 6 |
| AQR | `greenhouse:aqr` | 2026-12-25 20:20 | 42 | 0 | 30 |
| Arc Institute | `greenhouse:arcinstitute` | 2026-12-25 20:21 | 22 | 0 | 22 |
| Arcadia Science | `greenhouse:arcadiascience` | 2026-12-25 20:21 | 10 | 0 | 10 |
| Archer Aviation | `greenhouse:archer56` | 2026-12-25 20:20 | 68 | 0 | 65 |
| ARCO/Murray Canada | `greenhouse:arcocanada` | 2026-12-25 20:21 | 1 | 1 | 1 |
| Arize AI | `greenhouse:arizeai` | 2026-12-25 20:21 | 16 | 0 | 11 |
| AssemblyAI | `greenhouse:assemblyai` | 2026-12-25 20:20 | 22 | 0 | 18 |
| Assembly（原 Copilot） | `ashby:assembly` | 2026-12-25 20:20 | 4 | 0 | 4 |
| Astera Labs | `greenhouse:asteralabs` | 2026-12-25 20:20 | 181 | 7 | 90 |
| Astranis | `greenhouse:astranis` | 2026-12-25 20:20 | 143 | 0 | 142 |
| At-Bay | `greenhouse:atbayjobs` | 2026-12-25 20:21 | 23 | 0 | 23 |
| Attentive | `greenhouse:attentive` | 2026-12-25 20:20 | 35 | 0 | 33 |
| Aurora Solar | `ashby:aurorasolar` | 2026-12-25 20:20 | 2 | 0 | 2 |
| AutoTrader.ca | `greenhouse:autotradercanada` | 2026-12-25 20:21 | 34 | 34 | 0 |
| Axios | `greenhouse:axios` | 2026-12-25 20:20 | 46 | 0 | 28 |
| Axon | `greenhouse:axon` | 2026-12-25 20:21 | 447 | 8 | 345 |
| Axonius | `greenhouse:axonius` | 2026-12-25 20:20 | 18 | 1 | 6 |
| AXS | `greenhouse:axs` | 2026-12-25 20:21 | 20 | 0 | 18 |
| Axuall | `greenhouse:axuall` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Bankrate | `greenhouse:bankrate` | 2026-12-25 20:20 | 4 | 0 | 4 |
| Beam Therapeutics | `greenhouse:beamtherapeutics` | 2026-12-25 20:20 | 34 | 0 | 31 |
| BetterHelp | `greenhouse:betterhelp` | 2026-12-25 20:21 | 101 | 0 | 52 |
| BetterUp | `ashby:betterup` | 2026-12-25 20:20 | 8 | 1 | 6 |
| BGBx | `greenhouse:bgbx` | 2026-12-25 20:21 | 53 | 26 | 23 |
| BigID | `greenhouse:bigid` | 2026-12-25 20:20 | 14 | 0 | 7 |
| Bill.com | `greenhouse:billcom` | 2026-12-25 20:20 | 41 | 0 | 41 |
| billups | `ashby:billups` | 2026-12-25 20:21 | 17 | 6 | 3 |
| BitGo | `greenhouse:bitgo` | 2026-12-25 20:20 | 50 | 8 | 31 |
| Black Forest Labs | `ashby:black-forest-labs` | 2026-12-25 20:21 | 18 | 0 | 10 |
| Blackbird Interactive | `lever:blackbirdinteractive` | 2026-12-25 20:20 | 1 | 1 | 0 |
| Blend | `greenhouse:blend` | 2026-12-25 20:21 | 8 | 0 | 8 |
| Blockdaemon | `ashby:blockdaemon` | 2026-12-25 20:20 | 1 | 0 | 1 |
| Bloomreach | `greenhouse:bloomreach` | 2026-12-25 20:21 | 49 | 0 | 7 |
| Boulder Care | `ashby:boulder-care` | 2026-12-25 20:21 | 8 | 0 | 8 |
| Bradken | `greenhouse:bradken` | 2026-12-25 20:21 | 40 | 7 | 5 |
| Braintrust | `ashby:braintrust` | 2026-12-25 20:21 | 41 | 0 | 39 |
| Branch（薪酬支付） | `greenhouse:branch` | 2026-12-25 20:21 | 9 | 0 | 9 |
| Brave | `greenhouse:brave` | 2026-12-25 20:21 | 5 | 1 | 1 |
| Braze | `greenhouse:braze` | 2026-12-25 20:20 | 386 | 16 | 283 |
| Bridgewater | `greenhouse:bridgewater89` | 2026-12-25 20:20 | 16 | 0 | 15 |
| Brigit | `ashby:brigit` | 2026-12-25 20:20 | 10 | 0 | 10 |
| BRINC | `ashby:brinc` | 2026-12-25 20:21 | 27 | 0 | 27 |
| Buildkite | `greenhouse:buildkite` | 2026-12-25 20:20 | 14 | 0 | 10 |
| Built In | `greenhouse:builtin` | 2026-12-25 20:21 | 3 | 0 | 3 |
| Bungie | `greenhouse:bungie` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Butterfly Network | `greenhouse:butterflynetwork` | 2026-12-25 20:20 | 16 | 0 | 14 |
| BuzzFeed | `greenhouse:buzzfeed` | 2026-12-25 20:20 | 10 | 0 | 10 |
| Calendly | `greenhouse:calendly` | 2026-12-25 20:20 | 2 | 0 | 2 |
| Calico | `greenhouse:calicolabs` | 2026-12-25 20:20 | 37 | 0 | 37 |
| Calm | `greenhouse:calm` | 2026-12-25 20:20 | 2 | 0 | 2 |
| Candid Health | `ashby:candidhealth` | 2026-12-25 20:21 | 26 | 0 | 26 |
| Canopy Connect | `greenhouse:canopyconnect` | 2026-12-25 20:21 | 6 | 4 | 4 |
| Canvas Medical | `ashby:canvas-medical` | 2026-12-25 20:20 | 6 | 0 | 6 |
| Capella Space | `greenhouse:capellaspace` | 2026-12-25 20:20 | 14 | 0 | 14 |
| Capsule（视频编辑） | `ashby:capsule` | 2026-12-25 20:20 | 4 | 0 | 3 |
| Carrot Fertility | `greenhouse:carrotfertility` | 2026-12-25 20:21 | 10 | 0 | 1 |
| Carvana | `greenhouse:carvana` | 2026-12-25 20:20 | 1495 | 3 | 1361 |
| Catalant | `ashby:catalant` | 2026-12-25 20:21 | 8 | 0 | 8 |
| Cato Networks | `greenhouse:catonetworks` | 2026-12-25 20:20 | 107 | 0 | 26 |
| Celigo | `greenhouse:celigo` | 2026-12-25 20:20 | 12 | 0 | 8 |
| Celonis | `greenhouse:celonis` | 2026-12-25 20:20 | 249 | 2 | 63 |
| CertifID | `ashby:certifid` | 2026-12-25 20:21 | 3 | 0 | 3 |
| Certify OS | `ashby:certifyos` | 2026-12-25 20:21 | 19 | 0 | 7 |
| Certik | `lever:certik` | 2026-12-25 20:20 | 27 | 1 | 15 |
| Chan Zuckerberg Initiative | `greenhouse:chanzuckerberginitiative` | 2026-12-25 20:21 | 5 | 0 | 5 |
| Chaos Industries | `greenhouse:chaosindustries` | 2026-12-25 20:21 | 180 | 0 | 170 |
| ChargePoint | `greenhouse:chargepoint` | 2026-12-25 20:20 | 34 | 1 | 17 |
| ChartHop | `ashby:charthop` | 2026-12-25 20:20 | 1 | 0 | 1 |
| Chatbase | `ashby:chatbase` | 2026-12-25 20:21 | 16 | 12 | 1 |
| Chime | `greenhouse:chime` | 2026-12-25 20:20 | 75 | 0 | 75 |
| Circle.so | `ashby:circle` | 2026-12-25 20:20 | 4 | 0 | 4 |
| CircleCI | `greenhouse:circleci` | 2026-12-25 20:20 | 17 | 7 | 16 |
| ClassDojo | `ashby:classdojo` | 2026-12-25 20:20 | 13 | 0 | 13 |
| ClassPass | `ashby:classpass` | 2026-12-25 20:20 | 81 | 0 | 28 |
| Clay | `ashby:claylabs` | 2026-12-25 20:20 | 54 | 0 | 50 |
| Cleo（集成平台） | `greenhouse:cleo` | 2026-12-25 20:21 | 11 | 0 | 6 |
| Clever | `greenhouse:clever` | 2026-12-25 20:21 | 8 | 0 | 8 |
| ClickHouse | `ashby:clickhouse` | 2026-12-25 20:20 | 228 | 28 | 100 |
| ClickUp | `ashby:clickup` | 2026-12-25 20:20 | 41 | 3 | 25 |
| Clover Health | `greenhouse:cloverhealth` | 2026-12-25 20:20 | 50 | 4 | 46 |
| Coalition | `greenhouse:coalition` | 2026-12-25 20:21 | 33 | 7 | 20 |
| Cockroach Labs | `greenhouse:cockroachlabs` | 2026-12-25 20:20 | 7 | 1 | 5 |
| CoderPad | `ashby:coderpad` | 2026-12-25 20:20 | 8 | 0 | 6 |
| Cognition | `ashby:cognition` | 2026-12-25 20:20 | 188 | 0 | 87 |
| Cohere Health | `greenhouse:coherehealth` | 2026-12-25 20:21 | 58 | 0 | 28 |
| Collective Health | `greenhouse:collectivehealth` | 2026-12-25 20:21 | 5 | 0 | 5 |
| Collibra | `greenhouse:collibra` | 2026-12-25 20:20 | 20 | 0 | 12 |
| Cologix | `lever:cologix` | 2026-12-25 20:20 | 10 | 3 | 7 |
| Color Health | `ashby:color-health` | 2026-12-25 20:20 | 13 | 0 | 13 |
| Colossal Biosciences | `greenhouse:colossalbiosciences` | 2026-12-25 20:21 | 9 | 0 | 9 |
| Column | `ashby:column` | 2026-12-25 20:20 | 27 | 0 | 23 |
| CommerceIQ | `greenhouse:commerceiq` | 2026-12-25 20:21 | 14 | 0 | 5 |
| Commure | `ashby:commure` | 2026-12-25 20:20 | 64 | 0 | 49 |
| Compa | `ashby:compa` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Compass | `greenhouse:urbancompass` | 2026-12-25 20:20 | 56 | 0 | 52 |
| Conga | `greenhouse:conga` | 2026-12-25 20:21 | 43 | 4 | 18 |
| Connor, Clark & Lunn | `greenhouse:cclfg` | 2026-12-25 20:21 | 74 | 55 | 0 |
| Consensys | `ashby:consensys` | 2026-12-25 20:20 | 3 | 0 | 2 |
| Constructor | `ashby:constructor` | 2026-12-25 20:20 | 35 | 2 | 3 |
| Convene | `greenhouse:convene` | 2026-12-25 20:21 | 37 | 0 | 15 |
| Convex | `ashby:convex-dev` | 2026-12-25 20:21 | 9 | 0 | 9 |
| CoreWeave | `greenhouse:coreweave` | 2026-12-25 20:20 | 332 | 1 | 326 |
| Coupa | `lever:coupa` | 2026-12-25 20:20 | 41 | 0 | 5 |
| Cowbell | `greenhouse:cowbellcyber` | 2026-12-25 20:21 | 3 | 0 | 3 |
| Co–Star | `greenhouse:costar` | 2026-12-25 20:21 | 5 | 0 | 2 |
| Cresta | `greenhouse:cresta` | 2026-12-25 20:20 | 57 | 11 | 26 |
| Cribl | `ashby:cribl` | 2026-12-25 20:20 | 65 | 2 | 53 |
| Crunchyroll | `greenhouse:crunchyroll` | 2026-12-25 20:21 | 85 | 0 | 55 |
| Crusoe | `ashby:crusoe` | 2026-12-25 20:20 | 243 | 0 | 232 |
| Culture Amp | `greenhouse:cultureamp` | 2026-12-25 20:20 | 24 | 0 | 16 |
| Culture Biosciences | `greenhouse:culturebiosciences` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Current | `greenhouse:current81` | 2026-12-25 20:20 | 24 | 0 | 24 |
| Cyclic Materials | `greenhouse:cyclicmaterialsinc` | 2026-12-25 20:21 | 11 | 4 | 6 |
| d-Matrix | `ashby:d-matrix` | 2026-12-25 20:20 | 39 | 0 | 38 |
| DataCamp | `greenhouse:datacamp` | 2026-12-25 20:20 | 48 | 0 | 25 |
| Dave | `ashby:dave` | 2026-12-25 20:20 | 8 | 0 | 8 |
| Decagon | `ashby:decagon` | 2026-12-25 20:20 | 87 | 0 | 73 |
| Deepgram | `ashby:deepgram` | 2026-12-25 20:20 | 36 | 1 | 28 |
| Demandbase | `ashby:demandbase` | 2026-12-25 20:20 | 13 | 0 | 11 |
| DEPT | `greenhouse:dept` | 2026-12-25 20:21 | 229 | 29 | 70 |
| Dialpad | `greenhouse:dialpad` | 2026-12-25 20:20 | 15 | 0 | 11 |
| Diligent Corporation | `greenhouse:diligentcorporation` | 2026-12-25 20:21 | 12 | 4 | 4 |
| Directive | `ashby:directive` | 2026-12-25 20:21 | 57 | 30 | 31 |
| Disco（客户教育） | `ashby:disco` | 2026-12-25 20:20 | 2 | 2 | 0 |
| DISCO（法律科技） | `greenhouse:disco` | 2026-12-25 20:21 | 54 | 0 | 40 |
| Divergent | `greenhouse:divergent` | 2026-12-25 20:21 | 141 | 0 | 141 |
| Docebo | `ashby:docebo` | 2026-12-25 20:21 | 34 | 17 | 8 |
| Doma | `greenhouse:doma` | 2026-12-25 20:21 | 4 | 0 | 4 |
| Domino Data Lab | `greenhouse:dominodatalab` | 2026-12-25 20:20 | 12 | 1 | 9 |
| Doximity | `greenhouse:doximity` | 2026-12-25 20:21 | 14 | 0 | 14 |
| Dragos | `greenhouse:dragos` | 2026-12-25 20:20 | 69 | 0 | 49 |
| Drata | `ashby:drata` | 2026-12-25 20:20 | 7 | 0 | 6 |
| Dremio | `greenhouse:dremio` | 2026-12-25 20:20 | 9 | 0 | 1 |
| DRW | `greenhouse:drweng` | 2026-12-25 20:20 | 138 | 7 | 67 |
| Dune | `ashby:dune` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Dyno Therapeutics | `greenhouse:dynotherapeutics` | 2026-12-25 20:21 | 1 | 0 | 1 |
| EarnIn | `greenhouse:earnin` | 2026-12-25 20:21 | 31 | 1 | 22 |
| Eight Sleep | `ashby:eightsleep` | 2026-12-25 20:20 | 33 | 0 | 25 |
| Eikon Therapeutics | `greenhouse:eikontherapeutics` | 2026-12-25 20:20 | 16 | 0 | 15 |
| Elation Health | `greenhouse:elationhealth` | 2026-12-25 20:21 | 9 | 3 | 7 |
| Element Science | `greenhouse:elementscience` | 2026-12-25 20:21 | 4 | 0 | 3 |
| EliseAI | `ashby:eliseai` | 2026-12-25 20:21 | 120 | 19 | 113 |
| Encore Market Engagement | `greenhouse:encorem` | 2026-12-25 20:21 | 40 | 40 | 1 |
| Epic Games | `greenhouse:epicgames` | 2026-12-25 20:20 | 105 | 22 | 36 |
| Epidemic Sound | `ashby:epidemic-sound` | 2026-12-25 20:21 | 30 | 0 | 4 |
| Epirus | `greenhouse:epirus` | 2026-12-25 20:20 | 44 | 0 | 44 |
| Equip Health | `ashby:equip` | 2026-12-25 20:21 | 42 | 0 | 42 |
| EquipmentShare | `greenhouse:equipmentsharecom` | 2026-12-25 20:21 | 1041 | 0 | 1026 |
| Etched | `ashby:etched` | 2026-12-25 20:20 | 129 | 0 | 123 |
| Ethos | `greenhouse:ethoslife` | 2026-12-25 20:21 | 75 | 0 | 40 |
| Everlane | `greenhouse:everlane` | 2026-12-25 20:20 | 24 | 0 | 24 |
| Everlaw | `greenhouse:everlaw` | 2026-12-25 20:21 | 34 | 0 | 34 |
| Eve（法律 AI） | `greenhouse:eve` | 2026-12-25 20:21 | 14 | 0 | 14 |
| Evolve | `greenhouse:evolvevacationrental` | 2026-12-25 20:20 | 8 | 0 | 8 |
| Expel | `greenhouse:expel` | 2026-12-25 20:20 | 3 | 0 | 2 |
| Expensify | `ashby:expensify` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Extend（延保） | `greenhouse:extend` | 2026-12-25 20:21 | 12 | 0 | 9 |
| Extend（文档处理） | `ashby:extend` | 2026-12-25 20:21 | 5 | 0 | 5 |
| FacilityOS | `ashby:facilityos` | 2026-12-25 20:21 | 10 | 6 | 4 |
| Fanatics | `greenhouse:fanaticsinc` | 2026-12-25 20:21 | 45 | 0 | 44 |
| FanDuel | `greenhouse:fanduel` | 2026-12-25 20:21 | 102 | 3 | 86 |
| Faraday Future | `greenhouse:faradayfuture` | 2026-12-25 20:21 | 70 | 0 | 70 |
| Fay | `greenhouse:fay` | 2026-12-25 20:21 | 2 | 0 | 2 |
| Fervo Energy | `greenhouse:fervoenergy` | 2026-12-25 20:20 | 61 | 0 | 61 |
| Fetch | `greenhouse:fetch` | 2026-12-25 20:21 | 46 | 0 | 45 |
| Fictiv（MISUMI Americas） | `greenhouse:fictiv` | 2026-12-25 20:21 | 102 | 0 | 59 |
| Fireblocks | `greenhouse:fireblocks` | 2026-12-25 20:20 | 37 | 1 | 12 |
| Five9 | `greenhouse:five9` | 2026-12-25 20:20 | 96 | 0 | 45 |
| Flatiron Health | `greenhouse:flatironhealth` | 2026-12-25 20:20 | 39 | 0 | 7 |
| Fleetio | `greenhouse:fleetio` | 2026-12-25 20:21 | 13 | 5 | 10 |
| Flexiti | `greenhouse:flexiti` | 2026-12-25 20:20 | 3 | 3 | 0 |
| Flexport | `greenhouse:flexport` | 2026-12-25 20:20 | 231 | 3 | 110 |
| Flex（企业金融） | `ashby:flex` | 2026-12-25 20:20 | 23 | 1 | 20 |
| Flex（租金支付） | `greenhouse:flex` | 2026-12-25 20:21 | 47 | 0 | 45 |
| Flow Traders | `greenhouse:flowtraders` | 2026-12-25 20:20 | 42 | 0 | 12 |
| Form Energy | `ashby:formenergy` | 2026-12-25 20:20 | 169 | 0 | 169 |
| Formation Bio | `ashby:formationbio` | 2026-12-25 20:20 | 21 | 0 | 21 |
| Formlabs | `greenhouse:formlabs` | 2026-12-25 20:21 | 302 | 0 | 222 |
| Forter | `greenhouse:forter` | 2026-12-25 20:20 | 20 | 0 | 10 |
| Found（企业银行） | `ashby:found` | 2026-12-25 20:21 | 3 | 2 | 3 |
| FourKites | `greenhouse:fourkites` | 2026-12-25 20:21 | 13 | 0 | 9 |
| Freenome | `greenhouse:freenome` | 2026-12-25 20:20 | 29 | 0 | 10 |
| fuboTV | `greenhouse:fubotv` | 2026-12-25 20:21 | 5 | 0 | 5 |
| FullStory | `ashby:fullstory` | 2026-12-25 20:20 | 13 | 0 | 8 |
| Function Health | `ashby:function-health` | 2026-12-25 20:20 | 6 | 0 | 6 |
| Galaxy Digital | `greenhouse:galaxydigitalservices` | 2026-12-25 20:20 | 59 | 0 | 37 |
| Galileo（医疗） | `greenhouse:galileo` | 2026-12-25 20:21 | 15 | 0 | 15 |
| Gamma | `ashby:gamma` | 2026-12-25 20:20 | 18 | 0 | 18 |
| Garner Health | `greenhouse:garnerhealth` | 2026-12-25 20:21 | 50 | 0 | 32 |
| Gates Ventures | `greenhouse:gatesventures` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Gemini | `greenhouse:gemini` | 2026-12-25 20:20 | 5 | 0 | 5 |
| Generate Biomedicines | `greenhouse:generatebiomedicines` | 2026-12-25 20:20 | 14 | 0 | 13 |
| Genius Sports | `greenhouse:geniussports` | 2026-12-25 20:21 | 30 | 0 | 13 |
| Georgian | `ashby:georgian` | 2026-12-25 20:20 | 3 | 3 | 1 |
| Ginkgo Bioworks | `greenhouse:ginkgobioworks` | 2026-12-25 20:20 | 16 | 0 | 16 |
| Glean | `greenhouse:gleanwork` | 2026-12-25 20:20 | 111 | 2 | 91 |
| Glossier | `greenhouse:glossier` | 2026-12-25 20:20 | 10 | 0 | 10 |
| GOAT Group | `greenhouse:goatgroup` | 2026-12-25 20:20 | 9 | 0 | 9 |
| GoDaddy | `greenhouse:godaddy` | 2026-12-25 20:20 | 18 | 2 | 10 |
| GoFundMe | `greenhouse:gofundme` | 2026-12-25 20:21 | 31 | 0 | 20 |
| Gong | `greenhouse:gongio` | 2026-12-25 20:20 | 63 | 0 | 37 |
| Gopuff | `lever:gopuff` | 2026-12-25 20:20 | 759 | 3 | 719 |
| Grafana Labs | `greenhouse:grafanalabs` | 2026-12-25 20:20 | 97 | 12 | 37 |
| Great Minds | `greenhouse:greatminds` | 2026-12-25 20:21 | 17 | 0 | 12 |
| Greenhouse Software | `greenhouse:greenhouse` | 2026-12-25 20:20 | 23 | 6 | 9 |
| Groupon | `greenhouse:groupon` | 2026-12-25 20:21 | 21 | 0 | 8 |
| Grow Therapy | `ashby:grow-therapy` | 2026-12-25 20:20 | 34 | 0 | 34 |
| Guild | `greenhouse:guild` | 2026-12-25 20:20 | 2 | 0 | 2 |
| Gusto | `greenhouse:gusto` | 2026-12-25 20:20 | 87 | 8 | 87 |
| HackerRank | `greenhouse:hackerrank` | 2026-12-25 20:21 | 30 | 0 | 11 |
| Handshake | `ashby:handshake` | 2026-12-25 20:20 | 81 | 0 | 69 |
| Harbinger | `greenhouse:harbingermotors` | 2026-12-25 20:21 | 75 | 0 | 75 |
| Harbinger Health | `greenhouse:harbingerhealth` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Headway | `ashby:headway` | 2026-12-25 20:20 | 76 | 0 | 76 |
| Heirloom | `ashby:heirloomcarbon` | 2026-12-25 20:20 | 2 | 0 | 2 |
| Helion | `ashby:helion` | 2026-12-25 20:20 | 56 | 0 | 56 |
| HelloFresh | `greenhouse:hellofresh` | 2026-12-25 20:20 | 331 | 58 | 106 |
| Hex | `ashby:hex` | 2026-12-25 20:20 | 40 | 0 | 40 |
| HeyGen | `greenhouse:heygen` | 2026-12-25 20:21 | 22 | 7 | 22 |
| Highnote | `greenhouse:highnote` | 2026-12-25 20:21 | 8 | 0 | 7 |
| Hightouch | `ashby:hightouch` | 2026-12-25 20:20 | 1 | 0 | 1 |
| Hims & Hers | `ashby:hims-and-hers` | 2026-12-25 20:20 | 142 | 2 | 132 |
| Hinge Health | `ashby:hinge-health` | 2026-12-25 20:20 | 74 | 3 | 67 |
| Hippo | `greenhouse:hippo70` | 2026-12-25 20:21 | 24 | 0 | 24 |
| Honeycomb | `greenhouse:honeycomb` | 2026-12-25 20:20 | 13 | 3 | 8 |
| Honor | `greenhouse:honor` | 2026-12-25 20:21 | 14 | 0 | 3 |
| Hudl | `greenhouse:hudl` | 2026-12-25 20:21 | 56 | 0 | 30 |
| Hudson River Trading | `greenhouse:wehrtyou` | 2026-12-25 20:20 | 80 | 0 | 62 |
| Huntress | `greenhouse:huntress` | 2026-12-25 20:20 | 45 | 0 | 26 |
| Hut 8 | `greenhouse:hut8` | 2026-12-25 20:20 | 39 | 0 | 39 |
| Ibotta | `ashby:ibotta` | 2026-12-25 20:20 | 33 | 0 | 33 |
| Illumio | `ashby:illumio` | 2026-12-25 20:20 | 95 | 3 | 67 |
| Imbue | `greenhouse:imbue` | 2026-12-25 20:20 | 3 | 0 | 3 |
| IMC Trading | `greenhouse:imc` | 2026-12-25 20:20 | 141 | 0 | 65 |
| Included Health | `lever:includedhealth` | 2026-12-25 20:20 | 23 | 0 | 23 |
| Industrious | `ashby:industrious` | 2026-12-25 20:20 | 84 | 0 | 74 |
| Infinitus | `ashby:infinitus` | 2026-12-25 20:21 | 9 | 0 | 9 |
| Inflection AI | `greenhouse:inflectionai` | 2026-12-25 20:20 | 4 | 0 | 4 |
| InMobi | `greenhouse:inmobi` | 2026-12-25 20:21 | 55 | 0 | 9 |
| Inngest | `ashby:inngest` | 2026-12-25 20:21 | 3 | 0 | 3 |
| insitro | `ashby:insitro` | 2026-12-25 20:20 | 18 | 0 | 18 |
| Instawork | `greenhouse:instawork` | 2026-12-25 20:21 | 51 | 0 | 10 |
| Instructure | `ashby:instructure` | 2026-12-25 20:20 | 45 | 1 | 26 |
| Intercom（Fin） | `greenhouse:intercom` | 2026-12-25 20:20 | 168 | 0 | 68 |
| Ironclad | `ashby:ironcladhq` | 2026-12-25 20:20 | 27 | 0 | 22 |
| Isomorphic Labs | `greenhouse:isomorphiclabs` | 2026-12-25 20:20 | 41 | 0 | 12 |
| Iterable | `ashby:iterable` | 2026-12-25 20:20 | 23 | 0 | 15 |
| Jam Filled | `greenhouse:jamfilled` | 2026-12-25 20:20 | 2 | 2 | 0 |
| Jane Street | `greenhouse:janestreet` | 2026-12-25 20:20 | 212 | 0 | 79 |
| Jump Trading | `greenhouse:jumptrading` | 2026-12-25 20:20 | 57 | 0 | 16 |
| Justworks | `greenhouse:justworks` | 2026-12-25 20:20 | 90 | 4 | 84 |
| K2 Space | `greenhouse:k2spacecorporation` | 2026-12-25 20:20 | 250 | 0 | 234 |
| Kairos Power | `greenhouse:kairospower` | 2026-12-25 20:20 | 92 | 0 | 88 |
| Kapitus | `greenhouse:kapitus` | 2026-12-25 20:21 | 21 | 2 | 21 |
| Karat | `greenhouse:karat` | 2026-12-25 20:21 | 10 | 0 | 6 |
| Kasa Living | `greenhouse:kasa` | 2026-12-25 20:21 | 24 | 0 | 18 |
| KEV Group | `ashby:kev-group` | 2026-12-25 20:20 | 16 | 12 | 4 |
| Khan Academy | `greenhouse:khanacademy` | 2026-12-25 20:20 | 5 | 4 | 5 |
| Kin Insurance | `ashby:kin` | 2026-12-25 20:20 | 24 | 0 | 24 |
| Kindred（换房平台） | `ashby:kindred` | 2026-12-25 20:20 | 3 | 2 | 3 |
| Klaviyo | `greenhouse:klaviyo` | 2026-12-25 20:20 | 114 | 0 | 95 |
| Knownwell | `ashby:knownwell` | 2026-12-25 20:21 | 4 | 0 | 4 |
| KoBold Metals | `greenhouse:koboldmetals` | 2026-12-25 20:20 | 23 | 1 | 3 |
| Kodiak Robotics | `greenhouse:kodiak` | 2026-12-25 20:21 | 49 | 0 | 49 |
| Komodo Health | `greenhouse:komodohealth` | 2026-12-25 20:20 | 21 | 0 | 14 |
| Kong | `ashby:kong` | 2026-12-25 20:20 | 138 | 6 | 71 |
| Labelbox | `greenhouse:labelbox` | 2026-12-25 20:20 | 14 | 0 | 13 |
| Lambda | `ashby:lambda` | 2026-12-25 20:20 | 116 | 1 | 114 |
| LangChain | `ashby:langchain` | 2026-12-25 20:21 | 99 | 0 | 78 |
| LAPORTE（加拿大） | `greenhouse:englishcanada` | 2026-12-25 20:21 | 29 | 29 | 0 |
| Lattice | `greenhouse:lattice` | 2026-12-25 20:20 | 14 | 1 | 9 |
| LaunchDarkly | `greenhouse:launchdarkly` | 2026-12-25 20:20 | 29 | 0 | 17 |
| LayerZero | `ashby:layerzerolabs` | 2026-12-25 20:20 | 2 | 1 | 0 |
| Learneo（Course Hero） | `greenhouse:learneo` | 2026-12-25 20:21 | 2 | 2 | 2 |
| Legion | `greenhouse:legion` | 2026-12-25 20:21 | 22 | 0 | 4 |
| Legora | `ashby:legora` | 2026-12-25 20:20 | 320 | 8 | 141 |
| Lemonade | `ashby:lemonade` | 2026-12-25 20:20 | 57 | 0 | 21 |
| Lending Tree | `greenhouse:lendingtree` | 2026-12-25 20:20 | 21 | 0 | 19 |
| Liftoff | `greenhouse:liftoff` | 2026-12-25 20:21 | 31 | 3 | 15 |
| Lightmatter | `greenhouse:lightmatter` | 2026-12-25 20:20 | 78 | 13 | 65 |
| Lithic | `greenhouse:lithic` | 2026-12-25 20:21 | 12 | 6 | 11 |
| Litmus | `ashby:litmus` | 2026-12-25 20:21 | 34 | 20 | 10 |
| LlamaIndex | `ashby:llamaindex` | 2026-12-25 20:21 | 5 | 0 | 5 |
| Locus Robotics | `greenhouse:locusrobotics` | 2026-12-25 20:21 | 8 | 1 | 5 |
| Lucid Motors | `greenhouse:lucidmotors` | 2026-12-25 20:20 | 613 | 5 | 421 |
| Luma AI | `ashby:lumaai` | 2026-12-25 20:21 | 11 | 0 | 4 |
| Luma Health | `greenhouse:lumahealth` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Lush | `greenhouse:lush` | 2026-12-25 20:20 | 42 | 10 | 31 |
| Lyft | `greenhouse:lyft` | 2026-12-25 20:20 | 154 | 55 | 82 |
| Mach Industries | `greenhouse:machindustries` | 2026-12-25 20:21 | 202 | 0 | 202 |
| Machina Labs | `ashby:machina-labs` | 2026-12-25 20:20 | 30 | 0 | 29 |
| Main Street Health | `greenhouse:mainstreethealth` | 2026-12-25 20:21 | 11 | 0 | 11 |
| Man Group | `greenhouse:mangroup` | 2026-12-25 20:20 | 55 | 0 | 16 |
| Mark43 | `greenhouse:mark43` | 2026-12-25 20:21 | 34 | 1 | 10 |
| Markforged | `greenhouse:markforged` | 2026-12-25 20:21 | 4 | 0 | 3 |
| Maven Clinic | `ashby:maven-clinic` | 2026-12-25 20:20 | 44 | 0 | 24 |
| Maximizer | `greenhouse:maximizer` | 2026-12-25 20:21 | 5 | 5 | 0 |
| May Mobility | `greenhouse:maymobility` | 2026-12-25 20:21 | 37 | 0 | 36 |
| Maze Therapeutics | `greenhouse:mazetherapeutics` | 2026-12-25 20:20 | 6 | 0 | 6 |
| Medely | `ashby:medely` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Mercury | `greenhouse:mercury` | 2026-12-25 20:20 | 54 | 43 | 54 |
| Midi Health | `greenhouse:midihealth` | 2026-12-25 20:21 | 53 | 0 | 27 |
| Mimica | `ashby:mimica` | 2026-12-25 20:21 | 27 | 5 | 12 |
| Mindbody | `ashby:mindbody` | 2026-12-25 20:20 | 19 | 0 | 8 |
| Mixpanel | `greenhouse:mixpanel` | 2026-12-25 20:20 | 42 | 0 | 28 |
| Modern Health | `greenhouse:modernhealth` | 2026-12-25 20:21 | 5 | 0 | 5 |
| Modern Treasury | `ashby:moderntreasury` | 2026-12-25 20:20 | 4 | 0 | 4 |
| Moloco | `greenhouse:moloco` | 2026-12-25 20:21 | 45 | 0 | 34 |
| Money Mart | `greenhouse:moneymart` | 2026-12-25 20:21 | 86 | 72 | 14 |
| Monte Carlo | `ashby:montecarlodata` | 2026-12-25 20:20 | 10 | 0 | 9 |
| Mosaic（交易建模） | `ashby:mosaic` | 2026-12-25 20:20 | 5 | 0 | 5 |
| Motive | `greenhouse:gomotive` | 2026-12-25 20:21 | 187 | 17 | 87 |
| Mozilla | `greenhouse:mozilla` | 2026-12-25 20:20 | 129 | 15 | 9 |
| Muon Space | `greenhouse:muonspace` | 2026-12-25 20:20 | 113 | 0 | 90 |
| Naughty Dog | `greenhouse:naughtydog` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Navan | `greenhouse:tripactions` | 2026-12-25 20:20 | 232 | 8 | 129 |
| Neko Health | `ashby:neko-health` | 2026-12-25 20:20 | 88 | 0 | 36 |
| NerdWallet | `ashby:nerdwallet` | 2026-12-25 20:20 | 16 | 3 | 13 |
| Netskope | `greenhouse:netskope` | 2026-12-25 20:20 | 132 | 3 | 48 |
| Neuralink | `greenhouse:neuralink` | 2026-12-25 20:21 | 78 | 0 | 78 |
| NewLimit | `greenhouse:newlimit` | 2026-12-25 20:21 | 13 | 0 | 13 |
| Newsela | `greenhouse:newsela` | 2026-12-25 20:21 | 5 | 0 | 3 |
| NexHealth | `greenhouse:nexhealth` | 2026-12-25 20:21 | 50 | 1 | 49 |
| Next Insurance | `greenhouse:nextinsurance66` | 2026-12-25 20:21 | 34 | 0 | 20 |
| Nextdoor | `greenhouse:nextdoor` | 2026-12-25 20:20 | 34 | 0 | 34 |
| Nicola Wealth | `greenhouse:nicolawealth` | 2026-12-25 20:20 | 17 | 17 | 0 |
| Nimble Robotics | `greenhouse:nimblerobotics` | 2026-12-25 20:21 | 34 | 0 | 33 |
| Noetik | `greenhouse:noetik` | 2026-12-25 20:21 | 3 | 0 | 3 |
| Notable | `ashby:notable` | 2026-12-25 20:21 | 10 | 0 | 10 |
| Nourish | `greenhouse:usenourish` | 2026-12-25 20:21 | 79 | 0 | 70 |
| Nozomi Networks | `greenhouse:nozominetworks` | 2026-12-25 20:20 | 25 | 0 | 13 |
| Nuro | `greenhouse:nuro` | 2026-12-25 20:20 | 99 | 0 | 99 |
| Observe.AI | `greenhouse:observeai` | 2026-12-25 20:20 | 6 | 1 | 2 |
| Ocrolus | `ashby:ocrolus` | 2026-12-25 20:20 | 8 | 0 | 6 |
| Octant | `greenhouse:octantbio` | 2026-12-25 20:21 | 10 | 0 | 10 |
| Octave | `greenhouse:octave` | 2026-12-25 20:21 | 19 | 0 | 9 |
| Oklo | `greenhouse:oklo` | 2026-12-25 20:20 | 63 | 0 | 57 |
| Omada Health | `greenhouse:omadahealth` | 2026-12-25 20:20 | 23 | 0 | 23 |
| One Medical | `greenhouse:onemedical` | 2026-12-25 20:20 | 286 | 0 | 283 |
| Onebrief | `ashby:onebrief` | 2026-12-25 20:21 | 53 | 0 | 46 |
| OneTrust | `greenhouse:onetrust` | 2026-12-25 20:20 | 117 | 2 | 66 |
| OP Labs | `ashby:oplabs` | 2026-12-25 20:20 | 4 | 0 | 3 |
| Openly | `ashby:openly` | 2026-12-25 20:20 | 9 | 0 | 9 |
| OpenSea | `ashby:opensea` | 2026-12-25 20:20 | 2 | 0 | 2 |
| OpenSpace | `greenhouse:openspace` | 2026-12-25 20:21 | 13 | 2 | 6 |
| Ophelia | `greenhouse:ophelia` | 2026-12-25 20:21 | 14 | 0 | 13 |
| Oportun | `greenhouse:oportun` | 2026-12-25 20:21 | 49 | 0 | 29 |
| Optiver | `greenhouse:optiverus` | 2026-12-25 20:20 | 131 | 0 | 43 |
| Orca Security | `greenhouse:orcasecurity` | 2026-12-25 20:20 | 13 | 0 | 7 |
| Oscar Health | `greenhouse:oscar` | 2026-12-25 20:20 | 160 | 0 | 126 |
| Otter.ai | `greenhouse:otterai` | 2026-12-25 20:20 | 16 | 0 | 16 |
| Oura | `greenhouse:oura` | 2026-12-25 20:21 | 98 | 0 | 87 |
| Outrider | `greenhouse:outrider` | 2026-12-25 20:21 | 16 | 0 | 14 |
| Outschool | `ashby:outschool` | 2026-12-25 20:20 | 1 | 0 | 1 |
| Owner.com | `ashby:owner` | 2026-12-25 20:20 | 51 | 25 | 34 |
| Pacaso | `greenhouse:pacaso` | 2026-12-25 20:21 | 6 | 0 | 5 |
| Pagaya | `greenhouse:pagaya` | 2026-12-25 20:21 | 12 | 0 | 12 |
| Pair Team | `greenhouse:pairteam` | 2026-12-25 20:21 | 12 | 0 | 12 |
| PandaDoc | `ashby:pandadoc` | 2026-12-25 20:20 | 5 | 0 | 2 |
| Paradox | `ashby:paradox` | 2026-12-25 20:20 | 9 | 1 | 0 |
| Parker（电商金融） | `ashby:parker` | 2026-12-25 20:20 | 13 | 0 | 11 |
| Parkland Retirement Living | `greenhouse:parklandretirementcareers` | 2026-12-25 20:21 | 87 | 87 | 0 |
| Parse Biosciences | `greenhouse:parsebiosciences` | 2026-12-25 20:21 | 12 | 1 | 10 |
| Parsley Health | `greenhouse:parsleyhealth` | 2026-12-25 20:21 | 8 | 0 | 2 |
| Passage | `ashby:passage` | 2026-12-25 20:20 | 9 | 5 | 0 |
| Path Robotics | `greenhouse:pathrobotics` | 2026-12-25 20:21 | 88 | 0 | 83 |
| PathAI | `greenhouse:pathai` | 2026-12-25 20:21 | 16 | 0 | 14 |
| Patreon | `ashby:patreon` | 2026-12-25 20:20 | 10 | 0 | 9 |
| Paxos | `ashby:paxos` | 2026-12-25 20:20 | 23 | 0 | 21 |
| Payoneer | `greenhouse:payoneer` | 2026-12-25 20:21 | 107 | 0 | 7 |
| Pearl Health | `ashby:pearlhealth` | 2026-12-25 20:21 | 7 | 0 | 7 |
| Pendo | `greenhouse:pendo` | 2026-12-25 20:20 | 21 | 0 | 16 |
| Peregrine | `greenhouse:peregrinetechnologies` | 2026-12-25 20:21 | 64 | 0 | 62 |
| Persona | `ashby:persona` | 2026-12-25 20:20 | 9 | 0 | 9 |
| Philo | `ashby:philo` | 2026-12-25 20:20 | 2 | 0 | 2 |
| Physical Intelligence | `ashby:physicalintelligence` | 2026-12-25 20:20 | 40 | 0 | 40 |
| Picogrid | `ashby:picogrid` | 2026-12-25 20:21 | 28 | 0 | 27 |
| Pie Insurance | `greenhouse:pieinsurance` | 2026-12-25 20:21 | 20 | 0 | 20 |
| Pika | `ashby:pika` | 2026-12-25 20:21 | 12 | 0 | 12 |
| Pinecone | `ashby:pinecone` | 2026-12-25 20:21 | 10 | 0 | 9 |
| Pivot Bio | `greenhouse:pivotbio` | 2026-12-25 20:21 | 9 | 0 | 9 |
| Plaid | `ashby:plaid` | 2026-12-25 20:20 | 126 | 0 | 120 |
| Planet Labs | `greenhouse:planetlabs` | 2026-12-25 20:20 | 123 | 5 | 69 |
| PlanetScale | `greenhouse:planetscale` | 2026-12-25 20:21 | 6 | 0 | 5 |
| Platform Science | `greenhouse:platformscience` | 2026-12-25 20:21 | 17 | 0 | 1 |
| PlayStation | `greenhouse:sonyinteractiveentertainmentglobal` | 2026-12-25 20:21 | 170 | 7 | 107 |
| Point72 | `greenhouse:point72` | 2026-12-25 20:20 | 202 | 2 | 96 |
| Polygon Labs | `ashby:polygon-labs` | 2026-12-25 20:20 | 7 | 0 | 4 |
| Poshmark | `ashby:poshmark` | 2026-12-25 20:20 | 27 | 0 | 24 |
| Possible Finance | `ashby:possible-finance` | 2026-12-25 20:20 | 7 | 0 | 7 |
| Prefect | `ashby:prefect` | 2026-12-25 20:21 | 3 | 0 | 2 |
| Prime Medicine | `greenhouse:primemedicine` | 2026-12-25 20:21 | 13 | 0 | 12 |
| Primer（微型学校） | `ashby:primer` | 2026-12-25 20:21 | 13 | 0 | 13 |
| PrizePicks | `greenhouse:prizepicks` | 2026-12-25 20:21 | 17 | 0 | 11 |
| Profluent | `greenhouse:profluent` | 2026-12-25 20:21 | 9 | 0 | 9 |
| project44 | `greenhouse:project44` | 2026-12-25 20:21 | 8 | 0 | 3 |
| Propel（社会福利科技） | `ashby:propel` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Public | `greenhouse:public` | 2026-12-25 20:21 | 5 | 0 | 5 |
| PubMatic | `greenhouse:pubmatic` | 2026-12-25 20:21 | 84 | 3 | 39 |
| Qualia | `greenhouse:qualia` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Qualtrics | `greenhouse:qualtrics` | 2026-12-25 20:20 | 207 | 2 | 155 |
| Quantcast | `ashby:quantcast` | 2026-12-25 20:20 | 17 | 2 | 9 |
| Quantexa | `ashby:quantexa` | 2026-12-25 20:21 | 67 | 5 | 20 |
| Questrade | `greenhouse:questrade` | 2026-12-25 20:20 | 76 | 72 | 0 |
| Quora | `ashby:quora` | 2026-12-25 20:20 | 6 | 6 | 6 |
| Qventus | `greenhouse:qventus` | 2026-12-25 20:21 | 9 | 1 | 7 |
| Rad AI | `ashby:radai` | 2026-12-25 20:21 | 22 | 0 | 22 |
| Radiant（AI 基础设施） | `ashby:radiant` | 2026-12-25 20:20 | 47 | 0 | 1 |
| Range Group | `greenhouse:range` | 2026-12-25 20:21 | 26 | 19 | 3 |
| Range（财富管理） | `ashby:range` | 2026-12-25 20:21 | 52 | 0 | 52 |
| Ravenwake Games | `greenhouse:ravenwakegames` | 2026-12-25 20:21 | 15 | 15 | 2 |
| Recorded Future | `greenhouse:recordedfuture` | 2026-12-25 20:20 | 70 | 0 | 34 |
| Recursion | `greenhouse:recursionpharmaceuticals` | 2026-12-25 20:20 | 26 | 2 | 22 |
| Reducto | `ashby:reducto` | 2026-12-25 20:21 | 38 | 0 | 38 |
| Redwood Materials | `greenhouse:redwoodmaterials` | 2026-12-25 20:20 | 80 | 0 | 80 |
| Reka | `ashby:reka` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Relativity Space | `greenhouse:relativity` | 2026-12-25 20:20 | 342 | 0 | 335 |
| Relay Therapeutics | `greenhouse:relaytherapeutics` | 2026-12-25 20:20 | 14 | 0 | 14 |
| Reliable Robotics | `ashby:reliable-robotics` | 2026-12-25 20:21 | 61 | 0 | 61 |
| Rhombus Power | `greenhouse:rhombuspower` | 2026-12-25 20:21 | 13 | 0 | 9 |
| Riot Games | `greenhouse:riotgames` | 2026-12-25 20:20 | 189 | 0 | 92 |
| Ripple | `greenhouse:ripple` | 2026-12-25 20:20 | 97 | 1 | 59 |
| Riskified | `greenhouse:riskified` | 2026-12-25 20:20 | 46 | 0 | 4 |
| Rocket Lab | `greenhouse:rocketlab` | 2026-12-25 20:20 | 583 | 3 | 490 |
| Rocket Lawyer | `greenhouse:rocketlawyer` | 2026-12-25 20:21 | 9 | 0 | 6 |
| Rocket Money | `greenhouse:truebill` | 2026-12-25 20:21 | 8 | 0 | 8 |
| Rockstar Games | `greenhouse:rockstargames` | 2026-12-25 20:20 | 18 | 2 | 8 |
| Roku | `greenhouse:roku` | 2026-12-25 20:21 | 93 | 2 | 59 |
| Roofstock | `greenhouse:roofstock` | 2026-12-25 20:21 | 13 | 0 | 13 |
| Royal Vet | `greenhouse:royalvet` | 2026-12-25 20:21 | 21 | 14 | 7 |
| Rula | `ashby:rula` | 2026-12-25 20:21 | 24 | 0 | 24 |
| Runway（财务规划） | `ashby:runway` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Salesloft | `greenhouse:salesloft` | 2026-12-25 20:20 | 18 | 0 | 10 |
| SambaNova | `greenhouse:sambanovasystems` | 2026-12-25 20:20 | 98 | 0 | 83 |
| Sanity | `ashby:sanity` | 2026-12-25 20:20 | 35 | 8 | 20 |
| Saronic | `ashby:saronic` | 2026-12-25 20:20 | 347 | 0 | 345 |
| Schonfeld | `greenhouse:schonfeld` | 2026-12-25 20:20 | 60 | 0 | 23 |
| Schrödinger | `greenhouse:schrdinger` | 2026-12-25 20:21 | 34 | 0 | 22 |
| Scopely | `greenhouse:scopely` | 2026-12-25 20:21 | 158 | 6 | 38 |
| Scout Motors | `greenhouse:scoutmotors` | 2026-12-25 20:21 | 172 | 0 | 171 |
| SeatGeek | `greenhouse:seatgeek` | 2026-12-25 20:21 | 34 | 0 | 30 |
| Second Front Systems | `ashby:second-front-systems` | 2026-12-25 20:21 | 22 | 0 | 22 |
| Security Compass | `greenhouse:securitycompass` | 2026-12-25 20:20 | 2 | 2 | 0 |
| SecurityScorecard | `greenhouse:securityscorecard` | 2026-12-25 20:20 | 11 | 4 | 8 |
| SeekOut | `greenhouse:seekout` | 2026-12-25 20:21 | 3 | 0 | 2 |
| Seer | `greenhouse:seer` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Self Financial | `greenhouse:selffinancial` | 2026-12-25 20:21 | 10 | 0 | 10 |
| Serve Robotics | `ashby:serverobotics` | 2026-12-25 20:21 | 17 | 7 | 17 |
| ServiceTitan | `ashby:servicetitan` | 2026-12-25 20:20 | 76 | 7 | 45 |
| Sezzle | `greenhouse:sezzle` | 2026-12-25 20:21 | 126 | 0 | 2 |
| Shannex | `greenhouse:shannexcorporate` | 2026-12-25 20:21 | 14 | 14 | 0 |
| Shiftkey | `ashby:shiftkey` | 2026-12-25 20:21 | 4 | 0 | 4 |
| Showpad | `greenhouse:showpad` | 2026-12-25 20:20 | 23 | 0 | 10 |
| Sierra | `ashby:sierra` | 2026-12-25 20:20 | 195 | 11 | 110 |
| Sift | `ashby:sift` | 2026-12-25 20:20 | 5 | 0 | 4 |
| Sigma Computing | `greenhouse:sigmacomputing` | 2026-12-25 20:20 | 79 | 0 | 63 |
| Sila Nanotechnologies | `greenhouse:silananotechnologies` | 2026-12-25 20:20 | 39 | 0 | 39 |
| SingleStore | `greenhouse:singlestore` | 2026-12-25 20:20 | 35 | 0 | 24 |
| Singular Genomics | `greenhouse:singulargenomics` | 2026-12-25 20:21 | 6 | 0 | 3 |
| Skild AI | `greenhouse:skildai-careers` | 2026-12-25 20:20 | 56 | 0 | 43 |
| Skydio | `ashby:skydio` | 2026-12-25 20:20 | 197 | 2 | 173 |
| Sleeper | `ashby:sleeper` | 2026-12-25 20:20 | 6 | 0 | 6 |
| Slingshot Aerospace | `ashby:slingshot-aerospace` | 2026-12-25 20:20 | 4 | 0 | 4 |
| SmartRent | `greenhouse:smartrent` | 2026-12-25 20:21 | 5 | 0 | 5 |
| Smartsheet | `greenhouse:smartsheet` | 2026-12-25 20:20 | 76 | 0 | 38 |
| Snapdocs | `ashby:snapdocs` | 2026-12-25 20:20 | 2 | 0 | 2 |
| Snorkel AI | `greenhouse:snorkelai` | 2026-12-25 20:20 | 40 | 0 | 40 |
| Socure | `ashby:socure` | 2026-12-25 20:20 | 68 | 1 | 63 |
| Solid Power | `greenhouse:solidpower` | 2026-12-25 20:20 | 9 | 0 | 6 |
| SonderMind | `ashby:sondermind` | 2026-12-25 20:21 | 132 | 0 | 132 |
| Sonder（AI 实验室） | `ashby:sonder` | 2026-12-25 20:20 | 4 | 0 | 4 |
| Sony Pictures Imageworks | `greenhouse:sonypicturesimageworks` | 2026-12-25 20:20 | 46 | 46 | 1 |
| SpaceX | `greenhouse:spacex` | 2026-12-25 20:20 | 3636 | 1 | 3609 |
| Span | `ashby:span` | 2026-12-25 20:20 | 35 | 0 | 23 |
| SpotDraft | `ashby:spotdraft` | 2026-12-25 20:20 | 7 | 0 | 1 |
| Springboard | `greenhouse:springboard` | 2026-12-25 20:21 | 7 | 0 | 6 |
| Squarepoint | `greenhouse:squarepointcapital` | 2026-12-25 20:20 | 84 | 52 | 35 |
| Squarespace | `greenhouse:squarespace` | 2026-12-25 20:20 | 28 | 0 | 19 |
| Stability AI | `greenhouse:stabilityai` | 2026-12-25 20:20 | 5 | 0 | 3 |
| Stack AV | `greenhouse:stackav` | 2026-12-25 20:21 | 12 | 0 | 12 |
| Staffbase | `greenhouse:staffbase` | 2026-12-25 20:20 | 27 | 5 | 7 |
| Starburst | `greenhouse:starburst` | 2026-12-25 20:20 | 29 | 0 | 23 |
| Stitch Fix | `greenhouse:stitchfix` | 2026-12-25 20:20 | 9 | 0 | 9 |
| StockX | `greenhouse:stockx` | 2026-12-25 20:20 | 13 | 1 | 10 |
| Stoke Space | `greenhouse:stokespacetechnologies` | 2026-12-25 20:20 | 79 | 0 | 79 |
| Strava | `ashby:strava` | 2026-12-25 20:20 | 30 | 0 | 23 |
| Strive Health | `greenhouse:strivehealth` | 2026-12-25 20:21 | 27 | 0 | 26 |
| StubHub | `greenhouse:stubhubinc` | 2026-12-25 20:21 | 51 | 0 | 50 |
| Substack | `ashby:substack` | 2026-12-25 20:20 | 22 | 1 | 17 |
| Suki | `greenhouse:suki` | 2026-12-25 20:21 | 7 | 0 | 2 |
| Sumo Logic | `greenhouse:sumologic` | 2026-12-25 20:20 | 26 | 0 | 7 |
| Suno | `ashby:suno` | 2026-12-25 20:21 | 44 | 0 | 44 |
| Sword Health | `greenhouse:swordhealth` | 2026-12-25 20:20 | 19 | 1 | 9 |
| Sysdig | `lever:sysdig` | 2026-12-25 20:20 | 43 | 0 | 18 |
| Taboola | `greenhouse:taboola` | 2026-12-25 20:21 | 28 | 0 | 8 |
| Take-Two Interactive | `greenhouse:taketwo` | 2026-12-25 20:20 | 41 | 6 | 26 |
| Talkspace | `greenhouse:talkspace` | 2026-12-25 20:20 | 24 | 0 | 16 |
| Tanium | `greenhouse:tanium` | 2026-12-25 20:21 | 70 | 4 | 50 |
| Taskrabbit | `greenhouse:taskrabbit` | 2026-12-25 20:20 | 15 | 0 | 14 |
| Tava Health | `ashby:tavahealth` | 2026-12-25 20:21 | 2 | 0 | 2 |
| Tebra | `greenhouse:tebra` | 2026-12-25 20:21 | 14 | 0 | 10 |
| Tempo Energy | `greenhouse:tempo` | 2026-12-25 20:21 | 4 | 0 | 4 |
| Temporal | `ashby:temporal` | 2026-12-25 20:21 | 98 | 7 | 72 |
| Tessera Therapeutics | `greenhouse:tesseratherapeutics` | 2026-12-25 20:21 | 9 | 0 | 9 |
| The New York Times | `greenhouse:thenewyorktimes` | 2026-12-25 20:20 | 120 | 0 | 114 |
| The Trade Desk | `greenhouse:thetradedesk` | 2026-12-25 20:21 | 159 | 3 | 98 |
| Thoughtexchange | `greenhouse:thoughtexchange` | 2026-12-25 20:20 | 2 | 2 | 0 |
| Thumbtack | `ashby:thumbtack` | 2026-12-25 20:20 | 32 | 13 | 13 |
| Tia | `greenhouse:tia` | 2026-12-25 20:21 | 21 | 0 | 20 |
| Titan | `ashby:titan` | 2026-12-25 20:20 | 13 | 0 | 13 |
| Toast | `greenhouse:toast` | 2026-12-25 20:20 | 307 | 15 | 229 |
| Together AI | `greenhouse:togetherai` | 2026-12-25 20:20 | 81 | 0 | 64 |
| Tonal | `ashby:tonal` | 2026-12-25 20:20 | 25 | 5 | 20 |
| Tower Research Capital | `greenhouse:towerresearchcapital` | 2026-12-25 20:20 | 89 | 7 | 32 |
| Treasury Prime | `greenhouse:treasuryprime` | 2026-12-25 20:21 | 2 | 0 | 2 |
| Trexo Robotics | `ashby:trexo%20robotics` | 2026-12-25 20:21 | 5 | 2 | 3 |
| TribalScale | `greenhouse:tribalscale` | 2026-12-25 20:21 | 5 | 1 | 4 |
| True Anomaly | `greenhouse:trueanomalyinc` | 2026-12-25 20:20 | 194 | 0 | 193 |
| Truveta | `greenhouse:truveta` | 2026-12-25 20:21 | 36 | 0 | 15 |
| Turing | `greenhouse:turing` | 2026-12-25 20:20 | 31 | 0 | 22 |
| Turquoise Health | `ashby:turquoise-health` | 2026-12-25 20:21 | 9 | 0 | 9 |
| Twist Bioscience | `greenhouse:twistbioscience` | 2026-12-25 20:20 | 67 | 0 | 60 |
| Two Chairs | `greenhouse:twochairs` | 2026-12-25 20:21 | 40 | 0 | 39 |
| Uber Freight | `greenhouse:uberfreight` | 2026-12-25 20:21 | 88 | 16 | 60 |
| Udio | `greenhouse:udio` | 2026-12-25 20:21 | 5 | 0 | 5 |
| UiPath | `ashby:uipath` | 2026-12-25 20:20 | 105 | 5 | 31 |
| Ultima Genomics | `greenhouse:ultimagenomics` | 2026-12-25 20:21 | 23 | 0 | 20 |
| Umoja Biopharma | `greenhouse:umojabiopharma` | 2026-12-25 20:21 | 2 | 0 | 2 |
| Underdog Fantasy | `greenhouse:underdog` | 2026-12-25 20:21 | 6 | 0 | 6 |
| Union.ai | `ashby:union` | 2026-12-25 20:21 | 2 | 0 | 2 |
| Uniswap Labs | `ashby:uniswap` | 2026-12-25 20:20 | 3 | 0 | 3 |
| Upbound | `greenhouse:upbound` | 2026-12-25 20:21 | 6 | 0 | 2 |
| Upstart | `greenhouse:upstart` | 2026-12-25 20:20 | 55 | 0 | 55 |
| Upwork | `greenhouse:upwork` | 2026-12-25 20:20 | 5 | 0 | 1 |
| Valo Health | `greenhouse:valohealth` | 2026-12-25 20:21 | 3 | 0 | 3 |
| Vannevar Labs | `greenhouse:vannevarlabs` | 2026-12-25 20:21 | 34 | 0 | 18 |
| Vanta | `ashby:vanta` | 2026-12-25 20:20 | 37 | 2 | 14 |
| Varda Space | `greenhouse:vardaspace` | 2026-12-25 20:20 | 112 | 0 | 112 |
| Varicent | `greenhouse:varicent` | 2026-12-25 20:20 | 18 | 13 | 2 |
| Vast | `greenhouse:vast` | 2026-12-25 20:20 | 205 | 0 | 202 |
| Vectara | `greenhouse:vectara` | 2026-12-25 20:21 | 5 | 0 | 3 |
| Veracyte | `greenhouse:veracyte` | 2026-12-25 20:20 | 30 | 0 | 17 |
| Verkada | `greenhouse:verkada` | 2026-12-25 20:21 | 364 | 5 | 282 |
| Versapay | `lever:versapay` | 2026-12-25 20:20 | 21 | 10 | 11 |
| Vilya | `greenhouse:vilya` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Virta Health | `ashby:virtahealth` | 2026-12-25 20:20 | 9 | 0 | 9 |
| Virtu Financial | `greenhouse:virtu` | 2026-12-25 20:20 | 41 | 0 | 17 |
| Volta（AI 基础设施） | `ashby:volta` | 2026-12-25 20:20 | 60 | 0 | 29 |
| Vox Media | `greenhouse:voxmedia` | 2026-12-25 20:20 | 23 | 0 | 23 |
| VTS | `greenhouse:vts` | 2026-12-25 20:21 | 8 | 1 | 7 |
| Watershed | `ashby:watershed` | 2026-12-25 20:20 | 39 | 0 | 17 |
| Wattpad | `lever:wattpad` | 2026-12-25 20:20 | 17 | 0 | 17 |
| Waymo | `greenhouse:waymo` | 2026-12-25 20:20 | 303 | 1 | 244 |
| Wayve | `ashby:wayve` | 2026-12-25 20:20 | 136 | 2 | 73 |
| Weave | `ashby:weave` | 2026-12-25 20:20 | 18 | 0 | 17 |
| Weaviate | `ashby:weaviate` | 2026-12-25 20:21 | 1 | 0 | 1 |
| Webflow | `ashby:webflow` | 2026-12-25 20:20 | 17 | 7 | 12 |
| Wheel | `ashby:wheel` | 2026-12-25 20:21 | 2 | 0 | 2 |
| WHOOP | `ashby:whoop` | 2026-12-25 20:20 | 71 | 0 | 63 |
| Wistia | `ashby:wistia` | 2026-12-25 20:21 | 2 | 0 | 2 |
| Workato | `greenhouse:workato` | 2026-12-25 20:20 | 37 | 0 | 8 |
| Workhuman | `ashby:workhuman` | 2026-12-25 20:20 | 16 | 0 | 10 |
| Workit Health | `greenhouse:workithealth` | 2026-12-25 20:21 | 14 | 0 | 14 |
| Writer | `ashby:writer` | 2026-12-25 20:20 | 46 | 0 | 32 |
| Xenon Pharmaceuticals | `ashby:xenon` | 2026-12-25 20:20 | 47 | 4 | 43 |
| Xometry | `greenhouse:xometry` | 2026-12-25 20:21 | 275 | 0 | 246 |
| Yext | `greenhouse:yext` | 2026-12-25 20:21 | 27 | 0 | 12 |
| Yotpo | `greenhouse:yotpo` | 2026-12-25 20:21 | 7 | 2 | 1 |
| Zapier | `ashby:zapier` | 2026-12-25 20:20 | 2 | 0 | 1 |
| Zilliz | `ashby:zilliz` | 2026-12-25 20:21 | 13 | 0 | 10 |
| Zipline | `greenhouse:flyzipline` | 2026-12-25 20:20 | 251 | 0 | 219 |
| ZipRecruiter | `greenhouse:ziprecruiter` | 2026-12-25 20:21 | 38 | 0 | 22 |
| Zip（采购平台） | `ashby:zip` | 2026-12-25 20:20 | 112 | 20 | 64 |
| Zocdoc | `greenhouse:zocdoc` | 2026-12-25 20:21 | 63 | 0 | 51 |
| ZoomInfo | `greenhouse:zoominfo` | 2026-12-25 20:20 | 76 | 32 | 46 |
| Zoox | `lever:zoox` | 2026-12-25 20:20 | 286 | 0 | 284 |
| Zuora | `greenhouse:zuora` | 2026-12-25 20:20 | 42 | 0 | 22 |
| Zus Health | `ashby:zus-health` | 2026-12-25 20:20 | 4 | 0 | 4 |
| Zwift | `greenhouse:zwift` | 2026-12-25 20:21 | 7 | 0 | 4 |

### AJ-209（477）

| 公司 | 职位板 | 查询时间（UTC） | 职位数 | 加拿大 | 美国 |
|---|---|---|---:|---:|---:|
| 1-800 Contacts | `greenhouse:1800contacts` | 2026-12-25 20:38 | 5 | 0 | 5 |
| 15Five | `lever:15five` | 2026-12-25 20:57 | 5 | 0 | 5 |
| Abacus Insights | `greenhouse:abacusinsights` | 2026-12-25 20:38 | 14 | 0 | 7 |
| Absci | `ashby:absci` | 2026-12-25 20:38 | 10 | 1 | 10 |
| Accela | `greenhouse:accela` | 2026-12-25 20:38 | 8 | 0 | 8 |
| Acceldata | `lever:acceldata` | 2026-12-25 20:56 | 41 | 10 | 13 |
| Actian | `lever:actian` | 2026-12-25 20:56 | 6 | 0 | 2 |
| AcuityMD | `greenhouse:acuitymd` | 2026-12-25 20:38 | 13 | 0 | 13 |
| Ad Council | `greenhouse:adcouncil` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Addition Wealth | `lever:additionwealth` | 2026-12-25 20:56 | 9 | 1 | 3 |
| Afresh | `greenhouse:afresh` | 2026-12-25 20:38 | 13 | 0 | 11 |
| AfterShip | `greenhouse:aftership` | 2026-12-25 20:38 | 7 | 3 | 3 |
| AIRCO（原 Air Company） | `greenhouse:aircompany` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Alarm.com | `greenhouse:alarmcom` | 2026-12-25 20:38 | 93 | 0 | 68 |
| Allied Properties REIT | `lever:alliedreit` | 2026-12-25 20:56 | 9 | 9 | 0 |
| AllTrails | `lever:alltrails` | 2026-12-25 20:55 | 5 | 0 | 3 |
| Alo Yoga | `greenhouse:aloyoga` | 2026-12-25 20:38 | 412 | 12 | 244 |
| AlphaSense | `greenhouse:alphasense` | 2026-12-25 20:38 | 157 | 5 | 67 |
| Altana | `ashby:altana` | 2026-12-25 20:38 | 31 | 0 | 26 |
| Amperity | `greenhouse:amperity` | 2026-12-25 20:38 | 14 | 0 | 12 |
| Analytic Partners | `lever:analyticpartners` | 2026-12-25 20:56 | 22 | 0 | 15 |
| Anchorage Digital | `lever:anchorage` | 2026-12-25 20:55 | 9 | 1 | 6 |
| AngelList | `lever:angellist` | 2026-12-25 20:55 | 31 | 0 | 31 |
| Anomalo | `ashby:anomalo` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Apollo GraphQL | `ashby:apollo-graphql` | 2026-12-25 20:38 | 9 | 4 | 7 |
| Apply Digital | `lever:applydigital` | 2026-12-25 20:56 | 11 | 9 | 2 |
| AppsFlyer | `greenhouse:appsflyer` | 2026-12-25 20:38 | 41 | 0 | 3 |
| Apryse | `lever:apryse` | 2026-12-25 20:56 | 15 | 2 | 2 |
| Arc'teryx | `lever:arcteryx.com` | 2026-12-25 20:56 | 185 | 82 | 48 |
| Arcadia（医疗数据） | `lever:arcadia` | 2026-12-25 20:55 | 12 | 0 | 12 |
| Arcesium | `greenhouse:arcesiumllc` | 2026-12-25 20:38 | 42 | 0 | 14 |
| Arnett & Burgess Energy Services | `workable:abpipeliners` | 2026-12-25 20:26 | 6 | 6 | 0 |
| Arrive Logistics | `greenhouse:arrivelogistics` | 2026-12-25 20:38 | 78 | 0 | 54 |
| ARS Pharmaceuticals | `greenhouse:arspharmaceuticalsoperationsinc` | 2026-12-25 20:38 | 14 | 0 | 14 |
| Arsenal Bio | `lever:arsenalbio` | 2026-12-25 20:55 | 1 | 0 | 1 |
| Artera（癌症诊断AI） | `lever:artera` | 2026-12-25 20:56 | 4 | 0 | 4 |
| Artisan | `ashby:artisan` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Artsy | `ashby:artsy` | 2026-12-25 20:38 | 14 | 0 | 9 |
| Asimov | `ashby:asimov` | 2026-12-25 20:38 | 11 | 0 | 11 |
| Astera Institute | `ashby:astera` | 2026-12-25 20:38 | 47 | 0 | 47 |
| Atlan | `ashby:atlan` | 2026-12-25 20:38 | 6 | 0 | 1 |
| Atmosera | `lever:atmosera` | 2026-12-25 20:56 | 9 | 0 | 4 |
| Attain | `greenhouse:attain` | 2026-12-25 20:38 | 14 | 0 | 13 |
| Atticus | `ashby:atticus` | 2026-12-25 20:38 | 24 | 0 | 24 |
| Attio | `ashby:attio` | 2026-12-25 20:38 | 25 | 0 | 2 |
| Aura Frames | `greenhouse:aura` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Aura（身份安全） | `greenhouse:aura798` | 2026-12-25 20:38 | 6 | 0 | 5 |
| AutoLeap | `workable:autoleap` | 2026-12-25 20:19 | 9 | 1 | 1 |
| Automox | `greenhouse:automox` | 2026-12-25 20:38 | 2 | 0 | 2 |
| AvePoint | `greenhouse:avepoint` | 2026-12-25 20:38 | 277 | 0 | 66 |
| Aviso Wealth | `workable:aviso` | 2026-12-25 18:48 | 45 | 45 | 0 |
| Axle（生物信息） | `greenhouse:axle` | 2026-12-25 20:38 | 57 | 0 | 47 |
| Aya Healthcare | `greenhouse:ayahealthcare` | 2026-12-25 20:38 | 55 | 0 | 55 |
| Bardel Entertainment | `workable:bardel-entertainment` | 2026-12-25 20:20 | 5 | 5 | 0 |
| Basetwo | `workable:basetwo` | 2026-12-25 20:24 | 3 | 2 | 1 |
| Bath Fitter | `greenhouse:bathfitterdistributinginc` | 2026-12-25 20:38 | 27 | 2 | 24 |
| Beacon Biosignals | `greenhouse:beaconbiosignals` | 2026-12-25 20:38 | 15 | 0 | 12 |
| Beedie | `lever:beedie` | 2026-12-25 20:56 | 2 | 2 | 0 |
| Beyond Finance | `greenhouse:beyondfinance` | 2026-12-25 20:38 | 23 | 0 | 15 |
| Big Health | `lever:bighealth` | 2026-12-25 20:56 | 8 | 0 | 8 |
| Binti | `ashby:binti` | 2026-12-25 20:38 | 12 | 0 | 12 |
| Bishop Fox | `greenhouse:bishopfox` | 2026-12-25 20:38 | 10 | 0 | 10 |
| Bitwarden | `greenhouse:bitwarden` | 2026-12-25 20:38 | 21 | 0 | 11 |
| Bombas | `greenhouse:bombas` | 2026-12-25 20:38 | 8 | 0 | 8 |
| Bond Vet | `greenhouse:bondvet` | 2026-12-25 20:38 | 101 | 0 | 93 |
| Boulevard | `greenhouse:boulevard` | 2026-12-25 20:38 | 13 | 0 | 13 |
| BoxLunch & Hot Topic | `lever:boxlunch` | 2026-12-25 20:57 | 4644 | 233 | 4293 |
| Bright Machines | `lever:brightmachines` | 2026-12-25 20:55 | 14 | 0 | 7 |
| BrightEdge | `lever:brightedge` | 2026-12-25 20:56 | 18 | 0 | 10 |
| Brightwheel | `ashby:brightwheel` | 2026-12-25 20:38 | 20 | 0 | 15 |
| Brilliant | `lever:brilliant` | 2026-12-25 20:55 | 1 | 0 | 1 |
| Brooklinen | `ashby:brooklinen` | 2026-12-25 20:38 | 7 | 0 | 7 |
| Bubble | `ashby:bubble` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Bugcrowd | `greenhouse:bugcrowd` | 2026-12-25 20:38 | 12 | 0 | 6 |
| Buzz Solutions | `greenhouse:buzzsolutions` | 2026-12-25 20:38 | 9 | 0 | 4 |
| C3 AI | `greenhouse:c3iot` | 2026-12-25 20:38 | 90 | 0 | 76 |
| CallRail | `greenhouse:callrail` | 2026-12-25 20:38 | 17 | 0 | 17 |
| Capco | `greenhouse:capco` | 2026-12-25 20:38 | 652 | 40 | 27 |
| CaptivateIQ | `ashby:captivateiq` | 2026-12-25 20:38 | 17 | 13 | 15 |
| Carbon Robotics | `ashby:carbon-robotics` | 2026-12-25 20:38 | 6 | 0 | 5 |
| CarGurus | `greenhouse:cargurus` | 2026-12-25 20:38 | 42 | 1 | 37 |
| Carta Healthcare | `greenhouse:cartahealthcare` | 2026-12-25 20:38 | 15 | 0 | 15 |
| Celero Communications | `greenhouse:celerocommunicationsinc` | 2026-12-25 20:38 | 32 | 7 | 18 |
| Cellares | `lever:cellares` | 2026-12-25 20:56 | 1 | 0 | 1 |
| Censys | `greenhouse:censys` | 2026-12-25 20:38 | 27 | 15 | 23 |
| Chai Discovery | `ashby:chaidiscovery` | 2026-12-25 20:38 | 24 | 0 | 24 |
| Chainguard | `greenhouse:chainguard` | 2026-12-25 20:38 | 84 | 4 | 50 |
| Charlie Health | `greenhouse:charliehealth` | 2026-12-25 20:38 | 286 | 0 | 275 |
| Charm Industrial | `lever:charmindustrial` | 2026-12-25 20:55 | 9 | 0 | 9 |
| CharterUP | `greenhouse:charterup` | 2026-12-25 20:38 | 18 | 1 | 16 |
| Checkly | `ashby:checkly` | 2026-12-25 20:38 | 2 | 0 | 1 |
| Cherre | `lever:cherre` | 2026-12-25 20:55 | 1 | 0 | 1 |
| Chief | `ashby:chief` | 2026-12-25 20:38 | 3 | 0 | 3 |
| Choice Properties REIT | `workday:https://myview.wd3.myworkdayjobs.com/choice_properties_reit` | 2026-12-25 20:22 | 11 | 11 | 0 |
| ChowNow | `lever:chownow` | 2026-12-25 20:55 | 4 | 0 | 4 |
| Cinder | `ashby:cinder` | 2026-12-25 20:38 | 9 | 0 | 6 |
| Cirque du Soleil | `lever:cirquedusoleil` | 2026-12-25 20:57 | 47 | 20 | 22 |
| Citylitics | `workable:citylitics` | 2026-12-25 20:28 | 3 | 3 | 0 |
| Civis Analytics | `greenhouse:civisanalytics` | 2026-12-25 20:38 | 3 | 0 | 2 |
| Clarify Health | `lever:clarifyhealth` | 2026-12-25 20:57 | 3 | 0 | 3 |
| CLEAR | `greenhouse:clear` | 2026-12-25 20:38 | 63 | 0 | 62 |
| Clerk | `ashby:clerk` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Cloaked | `ashby:cloaked` | 2026-12-25 20:38 | 11 | 0 | 11 |
| Close | `ashby:close` | 2026-12-25 20:38 | 1 | 0 | 1 |
| CloudBees | `ashby:cloudbees` | 2026-12-25 20:38 | 25 | 0 | 11 |
| Cloudinary | `lever:cloudinary` | 2026-12-25 20:56 | 17 | 0 | 5 |
| CloudKitchens | `greenhouse:css` | 2026-12-25 20:38 | 25 | 0 | 17 |
| CloudZero | `ashby:cloudzero` | 2026-12-25 20:38 | 12 | 0 | 12 |
| Club Monaco | `greenhouse:clubmonaco` | 2026-12-25 20:38 | 16 | 9 | 0 |
| Coalesce | `ashby:coalesce` | 2026-12-25 20:38 | 4 | 0 | 2 |
| Coalfire | `lever:coalfire` | 2026-12-25 20:57 | 25 | 0 | 13 |
| Cobalt | `greenhouse:cobaltio` | 2026-12-25 20:38 | 6 | 0 | 4 |
| Cobalt Robotics | `lever:cobaltrobotics` | 2026-12-25 20:56 | 10 | 1 | 6 |
| Code and Theory | `greenhouse:codeandtheory` | 2026-12-25 20:38 | 51 | 0 | 37 |
| CodePath | `greenhouse:codepath` | 2026-12-25 20:38 | 11 | 0 | 11 |
| Commonwealth Fusion Systems | `lever:cfsenergy` | 2026-12-25 20:57 | 138 | 0 | 138 |
| Concert Health | `greenhouse:concerthealth` | 2026-12-25 20:38 | 10 | 0 | 10 |
| Connor, Clark & Lunn Private Capital | `greenhouse:pcm` | 2026-12-25 20:38 | 22 | 22 | 0 |
| Contentsquare | `lever:contentsquare` | 2026-12-25 20:55 | 18 | 0 | 5 |
| Contrast Security | `ashby:contrast-security` | 2026-12-25 20:38 | 2 | 0 | 1 |
| Convergent Research | `lever:convergentresearch` | 2026-12-25 20:56 | 30 | 0 | 29 |
| Conversica | `ashby:conversica` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Cortex | `greenhouse:cortex` | 2026-12-25 20:38 | 6 | 0 | 1 |
| Couchbase | `greenhouse:couchbaseinc` | 2026-12-25 20:38 | 22 | 0 | 8 |
| Cradle | `ashby:cradlebio` | 2026-12-25 20:38 | 6 | 0 | 2 |
| CreatorIQ | `ashby:creatoriq` | 2026-12-25 20:38 | 23 | 1 | 14 |
| Credible | `greenhouse:credible` | 2026-12-25 20:38 | 10 | 0 | 10 |
| Creyos | `workable:creyos` | 2026-12-25 18:49 | 9 | 3 | 6 |
| CUBE（监管科技） | `ashby:cube` | 2026-12-25 20:38 | 17 | 1 | 2 |
| Culdesac | `lever:culdesac` | 2026-12-25 20:56 | 1 | 0 | 1 |
| Cutover | `greenhouse:cutover` | 2026-12-25 20:38 | 4 | 0 | 3 |
| CX2 | `lever:cx2` | 2026-12-25 20:56 | 9 | 0 | 9 |
| CXT Software | `lever:cxtsoftware` | 2026-12-25 20:56 | 3 | 2 | 0 |
| Cyberhaven | `ashby:cyberhaven` | 2026-12-25 20:38 | 27 | 1 | 13 |
| Cyderes | `lever:cyderes` | 2026-12-25 20:57 | 12 | 1 | 3 |
| DailyPay | `ashby:dailypay` | 2026-12-25 20:38 | 12 | 0 | 12 |
| Daiya Foods | `greenhouse:daiyafoodsinc` | 2026-12-25 20:38 | 4 | 4 | 0 |
| Dandy | `ashby:dandy` | 2026-12-25 20:38 | 64 | 2 | 19 |
| Dashlane | `greenhouse:dashlane` | 2026-12-25 20:38 | 20 | 0 | 8 |
| DataGrail | `greenhouse:datagrail` | 2026-12-25 20:38 | 5 | 0 | 5 |
| DataHub（Acryl Data） | `greenhouse:acryldata` | 2026-12-25 20:38 | 5 | 0 | 4 |
| Deep Sky | `lever:deepsky` | 2026-12-25 20:57 | 8 | 7 | 1 |
| DeleteMe | `lever:deleteme` | 2026-12-25 20:56 | 8 | 0 | 7 |
| Delfi Diagnostics | `lever:delfidiagnostics` | 2026-12-25 20:56 | 8 | 0 | 8 |
| Dexterity | `lever:dexterity` | 2026-12-25 20:55 | 5 | 0 | 5 |
| DIALOG | `lever:dialogdesign` | 2026-12-25 20:56 | 14 | 14 | 1 |
| DigitalOcean | `greenhouse:digitalocean98` | 2026-12-25 20:38 | 122 | 0 | 93 |
| DISQO | `lever:disqo` | 2026-12-25 20:56 | 1 | 0 | 1 |
| DistillerSR | `workable:distillersr-inc` | 2026-12-25 20:26 | 1 | 1 | 0 |
| Doman Building Materials | `workable:doman-building-materials` | 2026-12-25 20:25 | 19 | 19 | 0 |
| DoorDash Canada | `greenhouse:doordashcanada` | 2026-12-25 20:38 | 34 | 34 | 0 |
| Duetto | `greenhouse:duettoresearch` | 2026-12-25 20:38 | 8 | 0 | 5 |
| Dutch | `lever:dutch` | 2026-12-25 20:57 | 29 | 5 | 24 |
| Ecosystem（能源工程） | `lever:ecosystem` | 2026-12-25 20:56 | 14 | 5 | 9 |
| Edmentum | `greenhouse:edmentum` | 2026-12-25 20:38 | 31 | 0 | 31 |
| Eliyan | `lever:eliyan` | 2026-12-25 20:56 | 20 | 7 | 20 |
| Elk Valley Resources | `lever:evr` | 2026-12-25 20:56 | 59 | 59 | 0 |
| Emburse | `lever:emburse` | 2026-12-25 20:56 | 46 | 10 | 26 |
| Eminent Valet | `workable:eminent-valet` | 2026-12-25 20:24 | 17 | 17 | 0 |
| Enable | `lever:enable` | 2026-12-25 20:56 | 3 | 1 | 1 |
| Endor Labs | `greenhouse:endorlabs` | 2026-12-25 20:38 | 29 | 0 | 21 |
| Entrata | `lever:entrata` | 2026-12-25 20:55 | 34 | 0 | 19 |
| Enveda | `lever:enveda` | 2026-12-25 20:56 | 7 | 0 | 4 |
| Envoy | `ashby:envoy` | 2026-12-25 20:38 | 26 | 0 | 24 |
| Everbridge | `lever:everbridge` | 2026-12-25 20:57 | 26 | 1 | 12 |
| Everlywell | `lever:everlywell` | 2026-12-25 20:56 | 14 | 0 | 14 |
| Evolv Technology | `workable:evolv-technology` | 2026-12-25 20:19 | 30 | 1 | 29 |
| Evolving Web | `workable:evolving-web` | 2026-12-25 20:24 | 13 | 13 | 0 |
| Export Development Canada | `workable:export-development-canada` | 2026-12-25 20:21 | 69 | 61 | 0 |
| Fandom | `greenhouse:fandom` | 2026-12-25 20:38 | 2 | 0 | 1 |
| FCB | `greenhouse:fcbworldwide` | 2026-12-25 20:38 | 1 | 1 | 1 |
| Finout | `ashby:finout` | 2026-12-25 20:38 | 12 | 0 | 10 |
| Fleet Data Centers | `greenhouse:fleet` | 2026-12-25 20:38 | 24 | 0 | 24 |
| Fleetworthy | `greenhouse:bestpass` | 2026-12-25 20:38 | 20 | 7 | 11 |
| Flinks | `workable:flinks` | 2026-12-25 20:24 | 4 | 4 | 0 |
| Flynn Group of Companies | `lever:flynncompanies` | 2026-12-25 20:56 | 113 | 79 | 31 |
| Foodsmart | `lever:foodsmart` | 2026-12-25 20:56 | 19 | 0 | 19 |
| Forbes Bros | `greenhouse:forbesbrosgroupofcompanies` | 2026-12-25 20:38 | 35 | 22 | 13 |
| Forward Networks | `greenhouse:forwardnetworks` | 2026-12-25 20:38 | 25 | 0 | 20 |
| Forward（嵌入式支付） | `greenhouse:forward` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Fundrise | `lever:fundrise` | 2026-12-25 20:55 | 1 | 0 | 1 |
| Futurpreneur | `workable:futurpreneur` | 2026-12-25 20:30 | 6 | 6 | 0 |
| G2 | `ashby:g2` | 2026-12-25 20:38 | 38 | 0 | 18 |
| Getty Images | `lever:gettyimages` | 2026-12-25 20:55 | 10 | 1 | 3 |
| GiveWell | `greenhouse:givewell` | 2026-12-25 20:38 | 8 | 0 | 8 |
| Go RH | `lever:gorh` | 2026-12-25 20:57 | 220 | 215 | 2 |
| GoGuardian | `greenhouse:goguardian` | 2026-12-25 20:38 | 9 | 0 | 8 |
| GoMaterials | `lever:gomaterials` | 2026-12-25 20:56 | 6 | 5 | 0 |
| Good Eggs | `lever:goodeggs` | 2026-12-25 20:57 | 1 | 0 | 1 |
| GoodRx | `ashby:goodrx` | 2026-12-25 20:38 | 9 | 0 | 9 |
| Gremlin | `greenhouse:gremlin` | 2026-12-25 20:38 | 1 | 0 | 1 |
| GreyNoise | `greenhouse:greynoiseintelligence` | 2026-12-25 20:38 | 6 | 0 | 3 |
| Grove Collaborative | `greenhouse:grovecollaborative` | 2026-12-25 20:38 | 9 | 0 | 5 |
| GumGum | `greenhouse:gumgum` | 2026-12-25 20:38 | 10 | 0 | 5 |
| H1 | `lever:h1` | 2026-12-25 20:57 | 20 | 0 | 16 |
| HackerOne | `ashby:hackerone` | 2026-12-25 20:38 | 14 | 0 | 11 |
| Harry's | `greenhouse:harrys` | 2026-12-25 20:38 | 11 | 0 | 10 |
| HealthJoy | `greenhouse:healthjoy` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Hearst | `greenhouse:hearst` | 2026-12-25 20:38 | 406 | 0 | 382 |
| Helm.ai | `ashby:helm-ai` | 2026-12-25 20:38 | 6 | 2 | 4 |
| Help Scout | `ashby:helpscout` | 2026-12-25 20:38 | 8 | 0 | 8 |
| Hermeus | `lever:hermeus` | 2026-12-25 20:55 | 80 | 0 | 80 |
| Highdive | `greenhouse:highdive` | 2026-12-25 20:38 | 9 | 9 | 0 |
| HomeLight | `greenhouse:homelight` | 2026-12-25 20:38 | 3 | 0 | 2 |
| Horizon3.ai | `ashby:horizon3ai` | 2026-12-25 20:38 | 179 | 3 | 148 |
| Hoxhunt | `ashby:hoxhunt` | 2026-12-25 20:38 | 13 | 0 | 3 |
| Human Rights Watch | `greenhouse:humanrightswatch` | 2026-12-25 20:38 | 19 | 3 | 10 |
| Hungryroot | `greenhouse:hungryroot` | 2026-12-25 20:38 | 4 | 0 | 1 |
| Hyperproof | `greenhouse:hyperproof` | 2026-12-25 20:38 | 4 | 0 | 3 |
| Iambic Therapeutics | `ashby:iambic-therapeutics` | 2026-12-25 20:38 | 24 | 0 | 23 |
| ID.me | `greenhouse:idme` | 2026-12-25 20:38 | 34 | 0 | 34 |
| IDEO | `greenhouse:ideo` | 2026-12-25 20:38 | 10 | 0 | 8 |
| IEX | `greenhouse:iex` | 2026-12-25 20:38 | 8 | 0 | 8 |
| iFIT | `greenhouse:ifit` | 2026-12-25 20:38 | 23 | 0 | 8 |
| Immuta | `lever:immuta` | 2026-12-25 20:56 | 6 | 0 | 5 |
| Imply | `greenhouse:imply` | 2026-12-25 20:38 | 2 | 0 | 2 |
| incident.io | `ashby:incident` | 2026-12-25 20:38 | 24 | 0 | 14 |
| InfluxData | `ashby:influxdata` | 2026-12-25 20:38 | 5 | 2 | 2 |
| International Business University | `greenhouse:internationalbusinessuniversity` | 2026-12-25 20:38 | 11 | 11 | 0 |
| Jam City | `lever:jamcity` | 2026-12-25 20:55 | 8 | 1 | 7 |
| Jamf | `greenhouse:jamf` | 2026-12-25 20:38 | 20 | 0 | 6 |
| JOEY Restaurants | `workable:joey-restaurants-1` | 2026-12-25 18:48 | 246 | 246 | 0 |
| JumpCloud | `lever:jumpcloud` | 2026-12-25 20:57 | 29 | 0 | 4 |
| Juno Veterinary | `greenhouse:junoveterinary` | 2026-12-25 20:38 | 16 | 16 | 0 |
| Ketch | `greenhouse:ketch` | 2026-12-25 20:38 | 13 | 0 | 8 |
| Kickstart Entertainment | `workable:kickstart-entertainment` | 2026-12-25 20:20 | 1 | 1 | 0 |
| Knock | `ashby:knock` | 2026-12-25 20:38 | 2 | 0 | 2 |
| KnowBe4 | `greenhouse:knowbe4` | 2026-12-25 20:38 | 71 | 0 | 12 |
| Kraken（能源软件） | `ashby:krakentech` | 2026-12-25 20:38 | 41 | 0 | 6 |
| Kyowa Kirin North America | `greenhouse:kyowakirinusa90` | 2026-12-25 20:38 | 18 | 0 | 17 |
| Lantern（数字产品公司） | `greenhouse:lanternstudiosinc` | 2026-12-25 20:38 | 21 | 15 | 16 |
| LeanTaaS | `lever:leantaas` | 2026-12-25 20:56 | 4 | 0 | 4 |
| Legalist | `greenhouse:legalist` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Legend | `lever:legend` | 2026-12-25 20:57 | 21 | 4 | 0 |
| Levio | `greenhouse:levio` | 2026-12-25 20:38 | 63 | 63 | 0 |
| Liberty Mutual Canada | `workable:liberty-mutual-canada` | 2026-12-25 18:48 | 15 | 15 | 0 |
| Lightning AI | `greenhouse:lightningai` | 2026-12-25 20:38 | 51 | 1 | 42 |
| Liquid Death | `greenhouse:liquiddeath` | 2026-12-25 20:38 | 1 | 0 | 1 |
| LOCAL Public Eatery | `workable:local-490` | 2026-12-25 20:20 | 114 | 114 | 0 |
| LogicGate | `ashby:logicgate` | 2026-12-25 20:38 | 11 | 0 | 11 |
| LogicMonitor | `greenhouse:logicmonitor` | 2026-12-25 20:38 | 35 | 0 | 13 |
| LogRocket | `lever:logrocket` | 2026-12-25 20:55 | 8 | 0 | 8 |
| Long View Systems | `lever:lvs1` | 2026-12-25 20:56 | 39 | 37 | 2 |
| Loop Returns | `lever:loopreturns` | 2026-12-25 20:56 | 4 | 0 | 4 |
| Lucidworks | `lever:lucidworks` | 2026-12-25 20:55 | 4 | 0 | 4 |
| Lumafield | `lever:lumafield` | 2026-12-25 20:57 | 27 | 0 | 27 |
| Lumotive | `lever:lumotive` | 2026-12-25 20:57 | 14 | 3 | 7 |
| Lyra Health | `lever:lyrahealth` | 2026-12-25 20:55 | 423 | 1 | 361 |
| M13 | `ashby:m13` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Magnolia | `greenhouse:magnolia` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Mapbox | `ashby:mapbox` | 2026-12-25 20:38 | 36 | 0 | 15 |
| Maple Reinders | `workable:maple-reinders` | 2026-12-25 20:25 | 11 | 11 | 0 |
| MasTec Purnell | `workable:mastec-purnell` | 2026-12-25 20:26 | 7 | 7 | 0 |
| Match Group | `lever:matchgroup` | 2026-12-25 20:55 | 65 | 3 | 41 |
| Material Security | `ashby:materialsecurity` | 2026-12-25 20:38 | 7 | 0 | 7 |
| Materialize | `ashby:materialize` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Matic | `greenhouse:matic` | 2026-12-25 20:38 | 8 | 0 | 6 |
| Matillion | `lever:matillion` | 2026-12-25 20:55 | 10 | 0 | 2 |
| Mattermost | `greenhouse:mattermost` | 2026-12-25 20:38 | 11 | 4 | 7 |
| MeridianLink | `ashby:meridianlink` | 2026-12-25 20:38 | 32 | 0 | 32 |
| Metabase | `lever:metabase` | 2026-12-25 20:55 | 21 | 0 | 20 |
| Metergy Solutions | `lever:metergysolutions` | 2026-12-25 20:56 | 12 | 8 | 4 |
| Misfits Market | `greenhouse:misfitsmarket` | 2026-12-25 20:38 | 40 | 0 | 10 |
| Mission Lane | `greenhouse:missionlane` | 2026-12-25 20:38 | 12 | 0 | 12 |
| Momentum Financial Services Group | `greenhouse:momentumfinancialservicesgroup` | 2026-12-25 20:38 | 17 | 13 | 1 |
| Morning Brew | `lever:morningbrew` | 2026-12-25 20:57 | 4 | 0 | 4 |
| Morning Consult | `ashby:morningconsult` | 2026-12-25 20:38 | 12 | 0 | 11 |
| MotherDuck | `ashby:motherduck` | 2026-12-25 20:38 | 7 | 0 | 5 |
| Motional | `greenhouse:motional` | 2026-12-25 20:38 | 76 | 0 | 64 |
| Movable Ink | `greenhouse:movableink` | 2026-12-25 20:38 | 19 | 16 | 3 |
| mthree | `greenhouse:mthreerecruitingportal` | 2026-12-25 20:38 | 58 | 25 | 22 |
| Multiply Labs | `lever:multiplylabs` | 2026-12-25 20:56 | 17 | 0 | 16 |
| Mutiny | `ashby:mutiny` | 2026-12-25 20:38 | 7 | 0 | 7 |
| MyFitnessPal | `greenhouse:myfitnesspal` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Mythic | `lever:mythic-ai.com` | 2026-12-25 20:56 | 28 | 3 | 21 |
| Narvar | `greenhouse:narvar` | 2026-12-25 20:38 | 7 | 3 | 4 |
| NATIONAL（公关公司） | `greenhouse:national` | 2026-12-25 20:39 | 6 | 6 | 0 |
| Nebius | `greenhouse:nebius` | 2026-12-25 20:38 | 316 | 1 | 93 |
| Neo4j | `greenhouse:neo4j` | 2026-12-25 20:38 | 54 | 1 | 18 |
| NetBox Labs | `ashby:netboxlabs` | 2026-12-25 20:38 | 18 | 0 | 13 |
| NetDocuments | `greenhouse:netdocuments` | 2026-12-25 20:38 | 12 | 0 | 10 |
| Netomi | `lever:netomi` | 2026-12-25 20:57 | 19 | 4 | 9 |
| NewsBreak | `greenhouse:newsbreak` | 2026-12-25 20:38 | 33 | 0 | 33 |
| Nift | `greenhouse:nift` | 2026-12-25 20:38 | 9 | 0 | 7 |
| Nightfall AI | `ashby:nightfall-ai` | 2026-12-25 20:38 | 14 | 1 | 6 |
| NinjaOne | `greenhouse:ninjaone` | 2026-12-25 20:38 | 154 | 0 | 102 |
| Nium | `lever:nium` | 2026-12-25 20:55 | 40 | 0 | 5 |
| Noodle | `lever:noodle` | 2026-12-25 20:57 | 4 | 0 | 4 |
| Nooks | `ashby:nooks` | 2026-12-25 20:38 | 61 | 0 | 57 |
| Nooks（涉密设施） | `greenhouse:nooks` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Northbeam | `greenhouse:northbeam` | 2026-12-25 20:38 | 30 | 8 | 21 |
| Nudge | `ashby:nudge` | 2026-12-25 20:38 | 20 | 0 | 20 |
| Nudge Security | `ashby:nudgesecurity` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Numeris | `lever:numeris` | 2026-12-25 20:56 | 2 | 2 | 0 |
| Offchain Labs | `lever:offchainlabs` | 2026-12-25 20:55 | 9 | 0 | 8 |
| OfferUp | `greenhouse:offerup` | 2026-12-25 20:38 | 6 | 0 | 3 |
| Ogilvy Health Canada | `greenhouse:ogilvyhealthcanada` | 2026-12-25 20:38 | 6 | 6 | 0 |
| Okanagan College | `lever:okanagan` | 2026-12-25 20:57 | 61 | 61 | 0 |
| Olipop | `greenhouse:olipop` | 2026-12-25 20:38 | 29 | 0 | 7 |
| Olo | `lever:olo` | 2026-12-25 20:55 | 11 | 0 | 4 |
| Omni Analytics | `ashby:omni` | 2026-12-25 20:38 | 27 | 0 | 19 |
| Opal Security | `ashby:opal` | 2026-12-25 20:38 | 10 | 0 | 10 |
| OpenTable | `greenhouse:opentable` | 2026-12-25 20:38 | 70 | 25 | 19 |
| OpenX | `lever:openx` | 2026-12-25 20:56 | 14 | 0 | 9 |
| Optix | `workable:optix` | 2026-12-25 20:20 | 2 | 2 | 0 |
| OpusClip | `ashby:opusclip` | 2026-12-25 20:38 | 12 | 2 | 9 |
| Orchard（农业AI） | `ashby:orchard` | 2026-12-25 20:38 | 31 | 0 | 21 |
| Orchard（房产） | `greenhouse:orchard` | 2026-12-25 20:38 | 32 | 0 | 31 |
| Orennia | `greenhouse:orennia` | 2026-12-25 20:38 | 10 | 4 | 2 |
| Orum | `ashby:orum` | 2026-12-25 20:38 | 3 | 0 | 3 |
| Osano | `greenhouse:osano` | 2026-12-25 20:38 | 10 | 0 | 1 |
| Osmo | `ashby:osmo` | 2026-12-25 20:38 | 45 | 0 | 45 |
| OTI Lumionics | `lever:otilumionics` | 2026-12-25 20:56 | 5 | 5 | 0 |
| Outreach | `lever:outreach` | 2026-12-25 20:55 | 14 | 0 | 10 |
| Overstory | `ashby:overstory` | 2026-12-25 20:38 | 11 | 9 | 9 |
| P3 Veterinary Partners | `lever:p3vetpartners` | 2026-12-25 20:57 | 55 | 55 | 0 |
| Pacific Energy Canada | `workable:woodfibre-management-limited` | 2026-12-25 20:29 | 22 | 22 | 0 |
| Panopto | `lever:panopto` | 2026-12-25 20:57 | 11 | 0 | 9 |
| Parachute Health | `greenhouse:parachutehealth` | 2026-12-25 20:38 | 10 | 0 | 10 |
| Parachute Home | `greenhouse:parachutehome` | 2026-12-25 20:38 | 9 | 0 | 9 |
| Parallel Domain | `lever:paralleldomain` | 2026-12-25 20:56 | 7 | 4 | 4 |
| Pendulum | `lever:pendulum` | 2026-12-25 20:57 | 5 | 0 | 5 |
| Perpay | `greenhouse:perpay` | 2026-12-25 20:38 | 13 | 0 | 13 |
| Peter Lucas Project Management | `workable:peterlucas` | 2026-12-25 20:20 | 29 | 5 | 24 |
| PHMG | `greenhouse:phmg` | 2026-12-25 20:38 | 21 | 0 | 5 |
| Pilot.com | `greenhouse:pilothq` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Pindrop | `greenhouse:pindropsecurity` | 2026-12-25 20:38 | 16 | 0 | 12 |
| Ping Identity | `greenhouse:pingidentity` | 2026-12-25 20:38 | 62 | 1 | 36 |
| Pivot | `ashby:pivot` | 2026-12-25 20:38 | 8 | 0 | 3 |
| Placer.ai | `greenhouse:placerlabs` | 2026-12-25 20:38 | 18 | 0 | 9 |
| Pomelo Care | `ashby:pomelo-care` | 2026-12-25 20:38 | 62 | 0 | 62 |
| Posit | `greenhouse:rstudio` | 2026-12-25 20:38 | 3 | 0 | 3 |
| Praxis Precision Medicines | `greenhouse:praxisprecisionmedicines` | 2026-12-25 20:38 | 55 | 0 | 54 |
| Primary（风投） | `ashby:primary` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Prose | `ashby:prose` | 2026-12-25 20:38 | 3 | 0 | 3 |
| Protolabs | `lever:protolabs` | 2026-12-25 20:55 | 72 | 0 | 57 |
| Pulumi | `greenhouse:pulumicorporation` | 2026-12-25 20:38 | 4 | 0 | 1 |
| Pure Storage | `greenhouse:purestorage` | 2026-12-25 20:38 | 454 | 3 | 225 |
| Pushpay | `greenhouse:pushpay` | 2026-12-25 20:38 | 17 | 0 | 9 |
| Quantum Metric | `lever:quantummetric` | 2026-12-25 20:55 | 8 | 0 | 3 |
| QuinStreet | `greenhouse:quinstreet` | 2026-12-25 20:38 | 26 | 1 | 18 |
| Quizlet | `ashby:quizlet-inc` | 2026-12-25 20:38 | 10 | 0 | 10 |
| Radar | `ashby:radar` | 2026-12-25 20:38 | 17 | 0 | 17 |
| RADAR（零售RFID） | `greenhouse:radar` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Rain | `ashby:rain` | 2026-12-25 20:38 | 46 | 0 | 42 |
| Rainmaker | `ashby:rainmaker` | 2026-12-25 20:38 | 21 | 0 | 20 |
| Reach Security | `ashby:reach` | 2026-12-25 20:38 | 6 | 0 | 4 |
| Redis | `ashby:redis` | 2026-12-25 20:38 | 26 | 3 | 8 |
| Rent the Runway | `greenhouse:renttherunway` | 2026-12-25 20:38 | 27 | 0 | 25 |
| Replicant | `ashby:replicant` | 2026-12-25 20:38 | 11 | 9 | 9 |
| Resilience（网络保险） | `greenhouse:resilience` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Restaurant365 | `lever:restaurant365` | 2026-12-25 20:55 | 49 | 0 | 43 |
| Reusables.com | `workable:reusables-dot-c-om` | 2026-12-25 20:20 | 5 | 5 | 0 |
| Revlon | `greenhouse:revloncorporate` | 2026-12-25 20:38 | 69 | 1 | 25 |
| Rightway | `greenhouse:rightwayhealthcare` | 2026-12-25 20:38 | 30 | 0 | 13 |
| RigUp | `greenhouse:rigup` | 2026-12-25 20:38 | 4 | 1 | 3 |
| RioCan | `lever:riocan` | 2026-12-25 20:56 | 6 | 6 | 0 |
| Ro | `lever:ro` | 2026-12-25 20:55 | 51 | 0 | 51 |
| Rothy's | `ashby:rothys` | 2026-12-25 20:38 | 45 | 0 | 45 |
| Route | `greenhouse:route` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Rover | `lever:rover` | 2026-12-25 20:57 | 12 | 0 | 9 |
| RunPod | `ashby:runpod` | 2026-12-25 20:38 | 15 | 0 | 13 |
| SageSure | `greenhouse:sagesure` | 2026-12-25 20:38 | 17 | 0 | 17 |
| Sana Benefits | `lever:sanabenefits` | 2026-12-25 20:57 | 10 | 0 | 10 |
| Saviynt | `lever:saviynt` | 2026-12-25 20:56 | 59 | 1 | 32 |
| Scalar | `ashby:scalar` | 2026-12-25 20:38 | 5 | 2 | 3 |
| Second Nature | `ashby:second-nature` | 2026-12-25 20:38 | 6 | 0 | 6 |
| Secureframe | `ashby:secureframe` | 2026-12-25 20:38 | 12 | 0 | 12 |
| Semgrep | `ashby:semgrep` | 2026-12-25 20:38 | 16 | 0 | 12 |
| Sendbird | `greenhouse:sendbird` | 2026-12-25 20:38 | 4 | 0 | 2 |
| SentiLink | `ashby:sentilink` | 2026-12-25 20:38 | 53 | 0 | 53 |
| Sentra（企业记忆 AI） | `ashby:sentra` | 2026-12-25 20:38 | 3 | 0 | 3 |
| Shield AI | `ashby:shield` | 2026-12-25 20:38 | 726 | 0 | 619 |
| Sid Lee | `greenhouse:sidlee` | 2026-12-25 20:38 | 19 | 17 | 2 |
| Sidecar Health | `greenhouse:sidecarhealth` | 2026-12-25 20:38 | 10 | 0 | 1 |
| Sidetrade | `workable:sidetrade` | 2026-12-25 20:25 | 21 | 6 | 6 |
| Signifyd | `greenhouse:signifyd95` | 2026-12-25 20:38 | 10 | 0 | 6 |
| Simon Data | `ashby:simondata` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Skyflow | `ashby:skyflow` | 2026-12-25 20:38 | 17 | 0 | 11 |
| SmartAsset | `ashby:smartasset` | 2026-12-25 20:38 | 1 | 0 | 1 |
| SMCP North America | `greenhouse:smcp` | 2026-12-25 20:38 | 30 | 2 | 28 |
| Socket | `ashby:socket` | 2026-12-25 20:38 | 27 | 4 | 21 |
| Sonar | `lever:sonarsource` | 2026-12-25 20:55 | 110 | 0 | 60 |
| Sophos | `ashby:sophos` | 2026-12-25 20:38 | 104 | 17 | 11 |
| Sovrn | `greenhouse:sovrn` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Sparkfund | `greenhouse:sparkfund` | 2026-12-25 20:38 | 7 | 0 | 6 |
| Spiria | `lever:spiria` | 2026-12-25 20:57 | 8 | 8 | 0 |
| SpotHero | `greenhouse:spothero` | 2026-12-25 20:38 | 9 | 2 | 8 |
| Sprout Social | `greenhouse:sproutsocial` | 2026-12-25 20:38 | 21 | 1 | 13 |
| SpryPoint | `lever:sprypointservices` | 2026-12-25 20:56 | 3 | 2 | 2 |
| SpyCloud | `greenhouse:spycloud` | 2026-12-25 20:38 | 8 | 0 | 5 |
| StarTree | `greenhouse:startree` | 2026-12-25 20:38 | 3 | 0 | 1 |
| Stash | `greenhouse:stashinvest` | 2026-12-25 20:38 | 8 | 0 | 4 |
| Storable | `greenhouse:storable` | 2026-12-25 20:38 | 37 | 0 | 37 |
| Stream | `ashby:stream` | 2026-12-25 20:38 | 7 | 1 | 3 |
| StreamNative | `greenhouse:streamnative` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Sunday（家用机器人） | `ashby:sunday` | 2026-12-25 20:38 | 35 | 0 | 35 |
| Sunrise Farms | `lever:sunrisefarms` | 2026-12-25 20:57 | 27 | 27 | 0 |
| Superside | `lever:superside` | 2026-12-25 20:57 | 11 | 2 | 0 |
| Symphony（通信平台） | `greenhouse:symphony` | 2026-12-25 20:38 | 17 | 0 | 6 |
| Synack | `greenhouse:synack` | 2026-12-25 20:38 | 7 | 0 | 5 |
| Syndio | `greenhouse:syndio` | 2026-12-25 20:38 | 9 | 1 | 8 |
| Synthego | `lever:synthego` | 2026-12-25 20:56 | 5 | 0 | 5 |
| Syntronic | `lever:syntronic` | 2026-12-25 20:57 | 34 | 26 | 8 |
| Systemex | `lever:systemex` | 2026-12-25 20:56 | 25 | 25 | 0 |
| TeamSnap | `lever:teamsnap` | 2026-12-25 20:57 | 9 | 0 | 9 |
| Tecsys | `workable:tecsys` | 2026-12-25 20:21 | 38 | 32 | 0 |
| Tekion | `ashby:tekion` | 2026-12-25 20:38 | 45 | 1 | 24 |
| Teleport | `ashby:goteleport` | 2026-12-25 20:38 | 31 | 0 | 25 |
| Teneo | `greenhouse:teneo` | 2026-12-25 20:38 | 52 | 3 | 15 |
| TensorWave | `ashby:tensorwave` | 2026-12-25 20:38 | 47 | 0 | 47 |
| The Athletic | `lever:theathletic` | 2026-12-25 20:57 | 7 | 0 | 7 |
| The Farmer's Dog | `greenhouse:thefarmersdog` | 2026-12-25 20:38 | 21 | 0 | 21 |
| The Knot Worldwide | `greenhouse:theknotworldwide` | 2026-12-25 20:38 | 44 | 0 | 30 |
| The Sales Factory | `lever:thesalesfactory` | 2026-12-25 20:56 | 10 | 10 | 0 |
| Thiess | `greenhouse:thiess` | 2026-12-25 20:38 | 6 | 4 | 2 |
| ThirdLove | `greenhouse:thirdlove` | 2026-12-25 20:38 | 8 | 0 | 8 |
| Thoropass | `greenhouse:thoropass` | 2026-12-25 20:38 | 5 | 0 | 3 |
| Thrive Market | `greenhouse:thrivemarket` | 2026-12-25 20:38 | 19 | 0 | 11 |
| TigerData（Timescale） | `ashby:tigerdata` | 2026-12-25 20:38 | 5 | 0 | 3 |
| Tines | `greenhouse:tines` | 2026-12-25 20:38 | 30 | 3 | 20 |
| tonies | `ashby:tonies` | 2026-12-25 20:38 | 21 | 0 | 3 |
| Too Good To Go | `ashby:toogoodtogo` | 2026-12-25 20:38 | 57 | 8 | 17 |
| Toptal | `lever:toptal` | 2026-12-25 20:55 | 11 | 1 | 10 |
| Torq | `greenhouse:torq` | 2026-12-25 20:38 | 39 | 0 | 25 |
| Trail Appliances | `lever:trailappliances` | 2026-12-25 20:57 | 16 | 16 | 0 |
| Transmit Security | `greenhouse:transmitsecurity` | 2026-12-25 20:38 | 9 | 0 | 1 |
| Tread | `ashby:tread` | 2026-12-25 20:38 | 6 | 0 | 6 |
| Triple Whale | `greenhouse:triplewhale` | 2026-12-25 20:38 | 14 | 0 | 9 |
| True Environmental | `lever:true-environmental` | 2026-12-25 20:56 | 56 | 7 | 47 |
| Trust & Will | `greenhouse:trustwill` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Twin Health | `greenhouse:twinhealth` | 2026-12-25 20:38 | 37 | 0 | 25 |
| Twingate | `lever:twingate` | 2026-12-25 20:56 | 3 | 0 | 3 |
| Two Six Technologies | `greenhouse:twosixtechnologies` | 2026-12-25 20:38 | 76 | 0 | 76 |
| Unify | `ashby:unify` | 2026-12-25 20:38 | 13 | 0 | 13 |
| Unite Us | `greenhouse:uniteus` | 2026-12-25 20:38 | 7 | 0 | 7 |
| Upgrade（消费金融） | `ashby:upgrade` | 2026-12-25 20:38 | 26 | 6 | 20 |
| UpKeep | `greenhouse:upkeep` | 2026-12-25 20:38 | 7 | 0 | 6 |
| Upside（返现平台） | `ashby:upside` | 2026-12-25 20:38 | 12 | 0 | 12 |
| Valard Construction | `workable:valard-construction-lp` | 2026-12-25 20:25 | 24 | 24 | 0 |
| Valon | `ashby:valon` | 2026-12-25 20:38 | 28 | 0 | 28 |
| Valsoft | `workable:valsoft-corp` | 2026-12-25 20:25 | 288 | 111 | 48 |
| Valtech | `greenhouse:valtech` | 2026-12-25 20:38 | 134 | 15 | 9 |
| Vantage | `ashby:vantage` | 2026-12-25 20:38 | 4 | 0 | 4 |
| Vast.ai | `ashby:vastai` | 2026-12-25 20:38 | 10 | 0 | 10 |
| Vaxcyte | `greenhouse:vaxcyte` | 2026-12-25 20:38 | 37 | 0 | 31 |
| Veriff | `greenhouse:veriff` | 2026-12-25 20:38 | 6 | 0 | 4 |
| Verifiable | `lever:verifiable` | 2026-12-25 20:56 | 1 | 0 | 1 |
| Verifone | `greenhouse:verifone` | 2026-12-25 20:38 | 35 | 0 | 9 |
| veritree | `workable:veritree` | 2026-12-25 20:19 | 7 | 7 | 0 |
| Vestwell | `greenhouse:vestwell` | 2026-12-25 20:38 | 31 | 0 | 31 |
| Via | `greenhouse:via` | 2026-12-25 20:38 | 191 | 5 | 123 |
| Victor Energy | `workable:victor-energy` | 2026-12-25 20:30 | 4 | 2 | 2 |
| VML Canada | `greenhouse:vmlcanadaen` | 2026-12-25 20:38 | 16 | 16 | 0 |
| Voltus | `lever:voltus` | 2026-12-25 20:57 | 10 | 0 | 10 |
| VRChat | `lever:vrchat` | 2026-12-25 20:55 | 6 | 0 | 6 |
| Vultr | `ashby:vultr` | 2026-12-25 20:38 | 72 | 0 | 63 |
| Wealthfront | `lever:wealthfront` | 2026-12-25 20:55 | 12 | 0 | 12 |
| Weedmaps | `greenhouse:weedmaps77` | 2026-12-25 20:38 | 2 | 0 | 2 |
| Weee! | `greenhouse:weee` | 2026-12-25 20:38 | 15 | 0 | 15 |
| WeightWatchers | `greenhouse:ww` | 2026-12-25 20:38 | 93 | 15 | 78 |
| Wellth | `ashby:wellth` | 2026-12-25 20:38 | 5 | 0 | 5 |
| Wiehler Mechanical | `greenhouse:wiehlermechanical` | 2026-12-25 20:38 | 9 | 9 | 0 |
| Wonderschool | `greenhouse:wonderschool` | 2026-12-25 20:38 | 35 | 0 | 30 |
| WorkBoard | `greenhouse:workboard` | 2026-12-25 20:38 | 4 | 0 | 3 |
| WorkOS | `ashby:workos` | 2026-12-25 20:38 | 29 | 21 | 29 |
| Wpromote | `lever:wpromote` | 2026-12-25 20:57 | 36 | 0 | 36 |
| Xero | `ashby:xero` | 2026-12-25 20:38 | 117 | 34 | 11 |
| Xsolla | `lever:xsolla` | 2026-12-25 20:57 | 177 | 42 | 38 |
| YipitData | `greenhouse:yipitdata` | 2026-12-25 20:38 | 35 | 0 | 28 |
| Yugabyte | `greenhouse:yugabyte` | 2026-12-25 20:38 | 21 | 0 | 16 |
| ZenBusiness | `greenhouse:zenbusiness` | 2026-12-25 20:38 | 5 | 0 | 2 |
| Zencore | `lever:zencore` | 2026-12-25 20:57 | 20 | 0 | 8 |
| Zenoti | `greenhouse:zenoti` | 2026-12-25 20:38 | 56 | 0 | 21 |
| Zola | `greenhouse:zola` | 2026-12-25 20:38 | 1 | 0 | 1 |
| Zoro | `greenhouse:zoro` | 2026-12-25 20:38 | 24 | 0 | 24 |
| Zulu Alpha Kilo | `greenhouse:zulualphakilo` | 2026-12-25 20:38 | 7 | 7 | 0 |
