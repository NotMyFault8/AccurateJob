# 公司名录扩充报告（AJ-202）

- 对象：`company-directory.csv`，分支 `copilot/company-directory`，基线 `d4f9d36`（619 家，直链 401）
- 日期：2026-12-25（UTC）
- 计数方法：脚本从 CSV 逐行统计；直链用 `src/accuratejob/ats.py` 的 `board_from_url` 逐条识别
- `docs/directory-freeze-report.md` 是基线之前的冻结快照，其中数字不随本次扩充更新

## 1. 总数

| 类别 | 基线 | 当前 |
|---|---:|---:|
| 直链（解析器可识别） | 401 | 1014 |
| 不支持 | 217 | 217 |
| 待验证（MEC） | 1 | 1 |
| **合计** | **619** | **1232** |

1014 条直链对应 1012 个独立职位板；共用同一板的是：Danaher、Beckman Coulter；Fivetran、dbt Labs。

| ATS | 直链家数 | 本次新增 |
|---|---:|---:|
| Greenhouse | 508 | 396 |
| Ashby | 290 | 206 |
| Workday | 126 | 0 |
| Lever | 52 | 11 |
| BambooHR | 21 | 0 |
| SmartRecruiters | 9 | 0 |
| Workable | 8 | 0 |
| **合计** | **1014** | **613** |

| 批次 | 新增 | 大 | 中 | 小 | 有加拿大职位 | 总部或主要业务在加拿大 |
|---|---:|---:|---:|---:|---:|---:|
| AJ-202 | 613 | 33 | 207 | 373 | 177 | 39 |

## 2. 核验方法与限度

每家新增公司都满足：公开职位 API 返回 200、当前至少有 1 个职位、至少 1 个职位在加拿大或美国、`robots.txt` 允许、职位正文或板名能对上公司身份。不满足的不收。

- **职位数**是查询当时的数，会变动；逐家的时间和数字见第 6 节。
- **robots.txt**：`boards-api.greenhouse.io`、`job-boards.greenhouse.io`、`api.lever.co`、`apply.workable.com`、`jobs.ashbyhq.com` 均允许所用路径。`api.ashbyhq.com/robots.txt` 返回 401，没有可读的规则，按 RFC 9309 视为未限制。`jobs.lever.co` 在本环境未放行，没有核对它的 robots；程序实际请求的是 `api.lever.co`。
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

下列板名与目标公司相同，但核对后不采用。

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

另有 Choice Properties REIT（<https://myview.wd3.myworkdayjobs.com/Choice_Properties_REIT>），域名已放行，但与 Loblaw、Holt Renfrew 等共用 `myview` 租户。尚未核验，未写入 CSV。

## 5. 需要决定：SmartRecruiters 的 robots

`api.smartrecruiters.com/robots.txt` 只对 `LinkedInBot` 开放 `/v1/companies/`，对其他访问者写的是 `Disallow: /`。因此本次没有新增 SmartRecruiters 公司。

基线里已有 9 家使用它（Indigo、AbbVie、Intuitive Surgical、Aecon、AECOM、Northwestern Medicine、Reitmans Canada、CIMA+、Assent），程序会请求这个 API。这些行本次没有改动，是否撤下需要负责人决定。

## 6. 逐家结果

### AJ-202（613）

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
| RouteThis | `ashby:highlightta` | 2026-12-25 20:21 | 27 | 17 | 8 |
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
