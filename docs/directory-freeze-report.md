# 公司名录冻结报告（AJ-176）

- 对象：`company-directory.csv`，分支 `copilot/company-directory`
- 冻结日期：2026-12-25（UTC）
- 统计基线：`d4f9d36`（619 家，含把 Nestlé 标为不支持的修改）；之后的扩充见 `docs/directory-expansion-report.md`，不计入本报告
- 计数方法：用脚本从 CSV 逐行统计；直链用 `src/accuratejob/ats.py` 的 `board_from_url` 逐条识别

## 1. 总数

| 类别 | 家数 |
|---|---:|
| 直链（解析器可识别 401） | 401 |
| 待验证 | 1 |
| 不支持 | 217 |
| **合计** | **619** |

## 2. 直链按 ATS 分布

| ATS | 家数 |
|---|---:|
| Workday | 126 |
| Greenhouse | 112 |
| Ashby | 84 |
| Lever | 41 |
| BambooHR | 21 |
| SmartRecruiters | 9 |
| Workable | 8 |
| **合计** | **401** |

## 3. 待验证

### MEC

官网招聘页对自动访问返回403，不绕过；检索到该页分列门店与Support Office职位入口，但未见其投递平台；Greenhouse、Ashby、Lever公开API按公司名未查到board；同名iCIMS站点属于其他公司，未采用。

Eluta 的列表页要求人机验证，没有绕过。

## 4. robots 标注

| 公司 | 当前状态 | 依据 |
|---|---|---|
| eBay | 不支持 | 不支持自动抓取；官方主职位板使用Workday，其robots.txt禁止自动访问，不探测、不绕过；robots仅允许子公司TCGplayer的board，不代表eBay，未采用 |
| Kraft Heinz | 不支持 | 检索确认官方职位发布在自有招聘站jobs.kraftheinz.com；旧Workday职位板KraftHeinz_Careers的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 |
| Verizon | 不支持 | 检索确认官方招聘站为mycareer.verizon.com；旧Workday职位板verizon-careers的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 |
| T-Mobile | 不支持 | 官网招聘站的申请链接指向Workday；该Workday职位板External的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 |
| Thermo Fisher Scientific | 不支持 | 检索确认官方招聘站为jobs.thermofisher.com；旧Workday职位板ThermoFisherCareers的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 |
| Zoom | 不支持 | 检索确认官方招聘站为careers.zoom.us；旧Workday职位板Zoom的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 |

## 5. 失效抽查

429、403 和未查到都不算失效；只有接口明确返回 404，或 robots 禁止访问，才撤下或修正链接。AJ-163 和 AJ-173 的数字来自当时会话的记录，本次没有重跑。

| 批次 | 样本 | 结果 |
|---|---|---|
| AJ-163 | Greenhouse、Ashby、Lever、SmartRecruiters 229 个板 | 227 个正常（其中 5 个 0 职位）；Zocks、Trellis 因域名未放行没查 |
| AJ-163 | Workday 10 家 | 2 家正常，其余 429 |
| AJ-163 | Workable | 查到第 5 家时 429，停止 |
| AJ-173 | Greenhouse 112、Ashby 84、Lever 41、SmartRecruiters 9、Workable 8，共 254 家全查 | 252 家正常（其中 6 家 0 职位）；Zocks、Trellis 失效，已修正 |
| AJ-173 | BambooHR 4 家 | 全部正常 |
| AJ-166/173 | Workday：Magna、FedEx、Walmart、Kraft Heinz | 前 3 家正常；Kraft Heinz 的 robots 禁止访问，已撤下直链。另有 17 次 429 |
| AJ-181（本次） | Workday 69 家 | 65 家正常，robots 禁止 4 家，其他异常 0 家；途中 429 共 1 次 |

**覆盖率：** 当前 401 条直链中，326 条至少有一次成功抽查，75 条没有（Workday 58，BambooHR 17）。

### 本次异常与修正

| 公司 | 结果 | 证据 | 处理 |
|---|---|---|---|
| Verizon | robots-disallow | `verizon.wd12.myworkdayjobs.com/robots.txt` 对 `User-agent: *` 写明 `Disallow: /verizon-careers/`；没有请求职位接口 | 撤下直链，改为官网 <https://mycareer.verizon.com/>，标为不支持 |
| T-Mobile | robots-disallow | `tmobile.wd1.myworkdayjobs.com/robots.txt` 对 `User-agent: *` 写明 `Disallow: /External/`；没有请求职位接口 | 撤下直链，改为官网 <https://careers.t-mobile.com/>，标为不支持 |
| Thermo Fisher Scientific | robots-disallow | `thermofisher.wd5.myworkdayjobs.com/robots.txt` 对 `User-agent: *` 写明 `Disallow: /ThermoFisherCareers/`；没有请求职位接口 | 撤下直链，改为官网 <https://jobs.thermofisher.com/>，标为不支持 |
| Zoom | robots-disallow | `zoom.wd5.myworkdayjobs.com/robots.txt` 对 `User-agent: *` 写明 `Disallow: /Zoom/`；没有请求职位接口 | 撤下直链，改为官网 <https://careers.zoom.us/>，标为不支持 |

### 本次逐家结果

接口返回的职位数是查询当时的数。部分 Workday 板的 `total` 正好是 2000，可能是接口上限，实际职位数或许更多。

| 公司 | 查询时间（UTC） | robots.txt | 接口状态 | 职位数 |
|---|---|---|---|---:|
| TD | 2026-12-25 10:07 | 允许 | 200 | 1751 |
| CIBC | 2026-12-25 10:07 | 允许 | 200 | 648 |
| Manulife | 2026-12-25 10:08 | 允许 | 200 | 605 |
| Fidelity Investments | 2026-12-25 10:08 | 允许 | 200 | 852 |
| Canadian Tire | 2026-12-25 10:09 | 允许 | 200 | 81 |
| Clio | 2026-12-25 10:09 | 允许 | 200 | 139 |
| Wells Fargo | 2026-12-25 10:10 | 允许 | 200 | 1419 |
| Morgan Stanley | 2026-12-25 10:10 | 允许 | 200 | 986 |
| BlackRock | 2026-12-25 10:11 | 允许 | 200 | 253 |
| PayPal | 2026-12-25 10:32 | 允许 | 200 | 495 |
| CPP Investments | 2026-12-25 10:32 | 允许 | 200 | 36 |
| OMERS | 2026-12-25 10:33 | 允许 | 200 | 39 |
| Adobe | 2026-12-25 10:33 | 允许 | 200 | 284 |
| Salesforce | 2026-12-25 10:34 | 允许 | 200 | 1163 |
| Tim Hortons | 2026-12-25 10:34 | 允许 | 200 | 134 |
| Procter & Gamble | 2026-12-25 10:35 | 允许 | 200 | 755 |
| Kimberly-Clark | 2026-12-25 10:35 | 允许 | 200 | 133 |
| Cleveland Clinic | 2026-12-25 10:36 | 允许 | 200 | 2296 |
| The Cigna Group | 2026-12-25 10:36 | 允许 | 200 | 454 |
| Elevance Health | 2026-12-25 10:37 | 允许 | 200 | 260 |
| Humana | 2026-12-25 10:37 | 允许 | 200 | 446 |
| Pfizer | 2026-12-25 10:41 | 允许 | 200 | 560 |
| Regeneron | 2026-12-25 10:41 | 允许 | 200 | 704 |
| Novartis | 2026-12-25 10:42 | 允许 | 200 | 875 |
| Roche | 2026-12-25 10:42 | 允许 | 200 | 1251 |
| GE HealthCare | 2026-12-25 10:43 | 允许 | 200 | 1067 |
| Verizon | 2026-12-25 10:43 | 禁止 | robots-disallow |  |
| T-Mobile | 2026-12-25 10:43 | 禁止 | robots-disallow |  |
| UPS | 2026-12-25 10:44 | 允许 | 200 | 1300 |
| AstraZeneca | 2026-12-25 10:44 | 允许 | 200 | 1381 |
| Eli Lilly | 2026-12-25 10:45 | 允许 | 200 | 799 |
| Bristol Myers Squibb | 2026-12-25 10:45 | 允许 | 200 | 655 |
| Sanofi | 2026-12-25 10:46 | 允许 | 200 | 1080 |
| Johnson & Johnson | 2026-12-25 10:49 | 允许 | 200 | 1525 |
| GSK | 2026-12-25 10:50 | 允许 | 200 | 847 |
| Bayer | 2026-12-25 10:50 | 允许 | 200 | 468 |
| Takeda | 2026-12-25 10:51 | 允许 | 200 | 1602 |
| CSL | 2026-12-25 10:51 | 允许 | 200 | 163 |
| Moderna | 2026-12-25 10:52 | 允许 | 200 | 255 |
| Vertex Pharmaceuticals | 2026-12-25 10:52 | 允许 | 200 | 264 |
| Thermo Fisher Scientific | 2026-12-25 10:53 | 禁止 | robots-disallow |  |
| Danaher | 2026-12-25 10:53 | 允许 | 200 | 1477 |
| Philips | 2026-12-25 10:54 | 允许 | 200 | 710 |
| Insulet Corporation | 2026-12-25 10:54 | 允许 | 200 | 150 |
| Guardant Health | 2026-12-25 10:55 | 允许 | 200 | 291 |
| Beckman Coulter | 2026-12-25 10:58 | 允许 | 200 | 1477 |
| Mass General Brigham | 2026-12-25 10:58 | 允许 | 200 | 2000 |
| Banner Health | 2026-12-25 10:59 | 允许 | 200 | 1325 |
| St. Jude Children's Research Hospital | 2026-12-25 10:59 | 允许 | 200 | 222 |
| Intact Financial | 2026-12-25 11:00 | 允许 | 200 | 143 |
| Aviva Canada | 2026-12-25 11:00 | 允许 | 200 | 139 |
| AGF Management | 2026-12-25 11:01 | 允许 | 200 | 10 |
| CI Financial | 2026-12-25 11:02 | 允许 | 200 | 72 |
| T. Rowe Price | 2026-12-25 11:02 | 允许 | 200 | 123 |
| Vanguard | 2026-12-25 11:03 | 允许 | 200 | 339 |
| Alimentation Couche-Tard | 2026-12-25 11:03 | 允许 | 200 | 2000 |
| Giant Tiger | 2026-12-25 11:04 | 允许 | 200 | 478 |
| Pet Valu | 2026-12-25 11:07 | 允许 | 200 | 423 |
| Pattison Food Group | 2026-12-25 11:07 | 允许 | 200 | 21 |
| Canada Goose | 2026-12-25 11:08 | 允许 | 200 | 73 |
| Holt Renfrew | 2026-12-25 11:09 | 允许 | 200 | 63 |
| Broadcom | 2026-12-25 11:09 | 允许 | 200 | 548 |
| HP Inc. | 2026-12-25 11:10 | 允许 | 200 | 837 |
| Rapid7 | 2026-12-25 11:10 | 允许 | 200 | 53 |
| Zoom | 2026-12-25 11:10 | 禁止 | robots-disallow |  |
| Unity | 2026-12-25 11:11 | 允许 | 200 | 106 |
| Ledcor | 2026-12-25 11:11 | 允许 | 200 | 261 |
| Ryder | 2026-12-25 11:12 | 允许 | 200 | 1693 |
| AIG | 2026-12-25 11:12 | 允许 | 200 | 368 |

### 仍未抽查

- **Workday，域名未放行（58 家）：** Sun Life、Capital One、The Home Depot、Boeing、Caterpillar、Enbridge、NVIDIA、Bank of America、Citigroup、U.S. Bank、State Street、Brookfield、Allstate、Travelers、Prudential Financial、Mastercard、Visa、Ontario Teachers’ Pension Plan、La Caisse、HOOPP、Intel、Palo Alto Networks、CrowdStrike、BlackBerry、Red Hat、Aritzia、Unilever、General Mills、Cineplex、Centene、Merck & Co.、Amgen、Gilead Sciences、Medtronic、Stryker、Abbott、BD、Jabil、Suncor、ConocoPhillips、AT&T、Accenture、Illumina、Edwards Lifesciences、ResMed、Alcon、Labcorp、Memorial Sloan Kettering Cancer Center、Desjardins、iA Financial Group、Beneva、Invesco、Workday、Johnson Controls、AltaGas、Northland Power、Comcast、EllisDon
- **BambooHR，域名未放行（17 家）：** Tulip、Encepta、GVF Group、Rally Assets、Canadian Strategic Missions、AVNAN、Flare、Critical Environment Technologies、NorthStar Earth & Space、Xradar、Convverge、FISPAN、FundThrough、Giatec Scientific、SideFX、CarbonCure、Thentia

这 75 行没有任何抽查结果，不能当作已确认有效。其中 56 行的备注只有“确信”，没有写依据（Workday 56，BambooHR 0）。本次 69 家 Workday 里有 4 家被 robots 禁止，所以剩下的 Workday 里也可能有同样情况。

## 6. 重复与共板审计

- **公司名：** 619 个名字没有重复。去掉大小写、重音符号和 Inc、Group 等常见后缀后再比，也没有重复。
- **直链共板：** 2 组。Danaher 与 Beckman Coulter 共用 `danaher.wd1.myworkdayjobs.com/DanaherJobs`；Fivetran 与 dbt Labs 共用 `fivetran`。前一组共用母公司的板，后一组两家已合并；备注里都写明了，保留。
- **不同的板：** 401 条直链对应 399 个板。相差的 2 条就是上面两组共板。
- **不支持的行：** Tangerine 用 Scotiabank 的招聘站，Juniper Networks 用 HPE 的招聘站。两组网址不同，均保留。

## 7. Indeed / LinkedIn 来源检查

- 链接指向 Indeed 或 LinkedIn 的行：**0**。
- 备注提到 Indeed 的行：**2**（Osmow's、Silver Hotel Group）；提到 LinkedIn 的行：**0**。
- 这两行记的是公司官网招聘页自己链接到 Indeed。证据来自官网，没有访问 Indeed，也没有用它的数据；两家都标为不支持。
- 这项检查只看 CSV 当前内容，无法排除搜索时看到过却没写进备注的结果。

## 8. 不支持：按平台分布

| 平台 | 家数 |
|---|---:|
| SAP SuccessFactors | 36 |
| Oracle Cloud HCM / Recruiting Cloud | 31 |
| 自建/自有招聘站 | 27 |
| Phenom | 20 |
| iCIMS | 13 |
| Avature | 12 |
| Eightfold | 11 |
| Oracle Taleo | 7 |
| UKG / UltiPro | 7 |
| Workday（robots禁止） | 5 |
| 多平台并用 | 5 |
| 无公开职位板 | 5 |
| ADP Workforce Now | 4 |
| Dayforce | 3 |
| JazzHR | 3 |
| Jobvite | 3 |
| Radancy / TalentBrew | 3 |
| Rippling | 3 |
| Breezy HR | 2 |
| Gem | 2 |
| Paradox / McHire | 2 |
| Push Operations | 2 |
| Attrax | 1 |
| CATS | 1 |
| CareerPlug | 1 |
| Clinch Talent | 1 |
| Collage | 1 |
| DirectEmployers / NLX | 1 |
| HiBob | 1 |
| Njoyn | 1 |
| VidCruiter | 1 |
| Workday（自定义主机） | 1 |
| hiringplatform.ca | 1 |
| **合计** | **217** |

“自建/自有招聘站”包括底层平台查不到的公司。“多平台并用”指备注里写了两种以上平台。归类由脚本按备注文字得出，个别公司由人工指定。

## 9. 不支持：逐家证据摘要

证据类型按备注文字划分：

| 类型 | 家数 | 含义 |
|---|---:|---|
| 官网/官方页面 | 142 | 备注写明来自公司官网、官方招聘站或官方声明 |
| 检索结果 | 38 | 主要依据是搜索结果 |
| 仅记平台名 | 27 | 备注只有平台名，没有写出处，是最弱的一类 |
| 网址格式 | 10 | 由招聘站的网址格式推断 |

### SAP SuccessFactors（36）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Scotiabank | 仅记平台名 | 平台：SAP SuccessFactors | <https://jobs.scotiabank.com/> |
| Rogers | 仅记平台名 | 平台：SAP SuccessFactors | <https://jobs.rogers.com/> |
| TELUS | 仅记平台名 | 平台：SAP SuccessFactors | <https://jobs.telus.com/> |
| Deloitte Canada | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.deloitte.com/ca/en/careers.html> |
| Empire / Sobeys | 检索结果 | 检索确认官方职位位于postings.sobeyscareers.com，URL格式为SAP SuccessFactors | <https://jobs.sobeyscareers.com/> |
| Nestlé | 检索结果 | 检索确认美国与加拿大官方职位页jobdetails.nestle.com，URL格式为SAP SuccessFactors；官网招聘页对自动访问返回403，不绕过；全球入口未核实 | <https://jobs.nestle.com/> |
| Compass Group Canada | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.compass-canada.com/careers> |
| Celestica | 官网/官方页面 | 官网Search for jobs使用SAP SuccessFactors | <https://careers.celestica.com/content/Search/?locale=en_US> |
| Hydro-Québec | 官网/官方页面 | 官网招聘站使用SAP SuccessFactors | <https://emploi.hydroquebec.com/> |
| NextEra Energy | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.nexteraenergy.com/careers.html> |
| SaskTel | 检索结果 | 检索确认官方招聘站，职位URL格式为SAP SuccessFactors | <https://jobs.sasktel.com/> |
| EY Canada | 官网/官方页面 | 官网职位搜索使用SAP SuccessFactors | <https://careers.ey.com/ey/search/?locationsearch=Canada> |
| PCL | 网址格式 | 官网链接careers.pcl.com，职位URL格式为SAP SuccessFactors | <https://careers.pcl.com/> |
| Novo Nordisk | 仅记平台名 | 平台：SAP SuccessFactors | <https://careers.novonordisk.com/> |
| BioNTech | 网址格式 | 官方招聘站URL格式为SAP SuccessFactors | <https://jobs.biontech.com/> |
| Tangerine | 官网/官方页面 | 官网招聘页链接Scotiabank招聘站，平台：SAP SuccessFactors | <https://jobs.scotiabank.com/Tangerine/go/Tangerine/2407617/> |
| Coast Capital | 检索结果 | 检索确认官方招聘站，职位URL格式为SAP SuccessFactors | <https://careers.coastcapitalsavings.com/> |
| Wawanesa | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.wawanesa.com/canada/careers> |
| Swiss Re | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://careers.swissre.com/> |
| Zurich Insurance | 网址格式 | 官方招聘站URL格式为SAP SuccessFactors | <https://www.careers.zurich.com/> |
| Janus Henderson | 检索结果 | 检索确认官方职位位于SAP SuccessFactors | <https://careers.janushenderson.com/> |
| Aldo Group | 官网/官方页面 | 官网招聘页链接SAP招聘站 | <https://www.aldogroup.com/en/careers> |
| Dynatrace | 仅记平台名 | 平台：SAP SuccessFactors | <https://apply.careers.dynatrace.com/jobs/> |
| Nutrien | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://jobs.nutrien.com/> |
| Cameco | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.cameco.com/careers> |
| Vestas | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://careers.vestas.com/> |
| FortisBC | 仅记平台名 | 平台：SAP SuccessFactors | <https://careers.fortisbc.com/> |
| Hydro One | 官网/官方页面 | 官网职位链接进入SAP SuccessFactors | <https://jobs.hydroone.com/search> |
| Pembina Pipeline | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.pembina.com/careers> |
| Dominion Energy | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://careers.dominionenergy.com/> |
| TransAlta | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://transalta.com/careers> |
| Kiewit | 官网/官方页面 | 官网招聘站使用SAP SuccessFactors | <https://kiewitcareers.kiewit.com/> |
| Hatch | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://www.hatch.com/en/Careers> |
| Purolator | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://careers.purolator.com/> |
| XPO | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://jobs.xpo.com/> |
| Amtrak | 官网/官方页面 | 官方招聘站由SAP SuccessFactors提供 | <https://careers.amtrak.com/> |

### Oracle Cloud HCM / Recruiting Cloud（31）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| American Express | 仅记平台名 | 平台：Oracle Recruiting Cloud | <https://careers.americanexpress.com/> |
| Ford | 官网/官方页面 | 官网职位投递链接指向Oracle Cloud HCM | <https://www.careers.ford.com/> |
| Marriott International | 仅记平台名 | 平台：Oracle Cloud HCM | <https://careers.marriott.com/> |
| JPMorgan Chase | 仅记平台名 | 平台：Oracle Cloud HCM | <https://www.jpmorganchase.com/careers> |
| Chubb | 仅记平台名 | 平台：Oracle Cloud HCM | <https://careers.chubb.com/> |
| Oracle | 网址格式 | 官方招聘站URL格式为Oracle Cloud HCM | <https://careers.oracle.com/en/sites/jobsearch> |
| Hilton | 官网/官方页面 | 官网Search Jobs链接至Oracle Cloud HCM | <https://efet.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs> |
| Mayo Clinic | 官网/官方页面 | 官网职位投递链接指向Oracle Cloud HCM | <https://jobs.mayoclinic.org/> |
| Hologic | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://careers.hologic.com/> |
| Emerson | 检索结果 | 检索确认官方职位位于Oracle Cloud HCM | <https://www.emerson.com/en/corporate/careers> |
| Honeywell | 网址格式 | 官方招聘站URL格式为Oracle Cloud HCM | <https://careers.honeywell.com/en/sites/Honeywell> |
| Canadian Natural Resources | 官网/官方页面 | 官网职位链接至Oracle Cloud HCM | <https://ehaa.fa.ca2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CNRL-Professional> |
| WSP | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://www.wsp.com/en-gl/careers> |
| Quest Diagnostics | 官网/官方页面 | 官网职位投递链接指向Oracle Cloud HCM | <https://careers.questdiagnostics.com/> |
| Providence | 检索结果 | 检索确认官方招聘站为Oracle Cloud HCM | <https://evac.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs> |
| Northwell Health | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://jobs.northwell.edu/> |
| Cedars-Sinai | 官网/官方页面 | 官网职位投递链接指向Oracle Cloud HCM | <https://careers.cshs.org/> |
| Mount Sinai Health System | 检索结果 | 检索确认官方招聘站为Oracle Cloud HCM | <https://ejis.fa.us6.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX/jobs> |
| Myriad Genetics | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://myriad.com/careers/> |
| Definity Financial | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://careers.definityfinancial.com/> |
| Staples Canada | 网址格式 | 官方招聘站URL格式为Oracle Cloud HCM | <https://careers.staples.ca/hcmUI/CandidateExperience/en/sites/StaplesCanada> |
| Sleep Country Canada | 官网/官方页面 | 官网职位位于Oracle Cloud HCM；旧SmartRecruiters board为0个职位 | <https://en.sleepcountry.ca/careers> |
| Calgary Co-op | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://fa-etus-saasfaprod1.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_2004> |
| Dell Technologies | 仅记平台名 | 平台：Oracle Recruiting Cloud | <https://jobs.dell.com/> |
| Fortinet | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://www.fortinet.com/corporate/about-us/careers> |
| FirstEnergy | 检索结果 | 检索确认官方职位位于Oracle Cloud HCM | <https://careers.firstenergycorp.com/> |
| Nokia | 网址格式 | 官方招聘站URL格式为Oracle Cloud HCM | <https://jobs.nokia.com/en/sites/CX_1> |
| EXP | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://elcn.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX/> |
| Terracon | 官网/官方页面 | 官网职位投递链接指向Oracle Cloud HCM | <https://careers.terracon.com/> |
| Metrolinx | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://www.metrolinx.com/en/about-us/careers> |
| CSX | 官网/官方页面 | 官网招聘页链接Oracle Cloud HCM | <https://csx.com/working-at-csx> |

### 自建/自有招聘站（27）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Costco | 官网/官方页面 | 官网自建职位页 | <https://www.costco.com/jobs.html> |
| Shopify | 官网/官方页面 | 官网自建职位页 | <https://www.shopify.com/careers> |
| Coursera | 官网/官方页面 | 官网招聘页组件未暴露可解析的官方Greenhouse board/API | <https://careers.coursera.com/> |
| Goldman Sachs | 官网/官方页面 | 官网职位入口为自有门户higher.gs.com；Avature仅用于招聘活动 | <https://www.goldmansachs.com/careers> |
| Progressive | 检索结果 | 检索确认官方职位发布在自有招聘站careers.progressive.com，非受支持的ATS域名；该站对自动访问返回403，不绕过；底层平台未知 | <https://careers.progressive.com/search/jobs/> |
| Amazon | 官网/官方页面 | 官网自建职位站，官方职位接口可用 | <https://www.amazon.jobs/en> |
| Google | 官网/官方页面 | 官网自建职位站 | <https://www.google.com/about/careers/applications/> |
| Apple | 官网/官方页面 | 官网自建职位站 | <https://jobs.apple.com/en-us/search> |
| Uber | 官网/官方页面 | 官方招聘门户未暴露可解析的Greenhouse board/API | <https://jobs.uber.com/en/> |
| Meta | 官网/官方页面 | 官网自建职位站 | <https://www.metacareers.com> |
| Dollarama | 官网/官方页面 | 官网自建门店职位及申请页；总部职位系统未确认 | <https://www.dollarama.com/en-CA/careers/locations/stores-near-me> |
| Metro Inc. | 官网/官方页面 | 官方招聘站跳转至自有域名职位页talent.metro.ca，未见受支持board；原jobs.metro.ca无法连接 | <https://careers.metro.ca/> |
| Kraft Heinz | 检索结果 | 检索确认官方职位发布在自有招聘站jobs.kraftheinz.com；旧Workday职位板KraftHeinz_Careers的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 | <https://jobs.kraftheinz.com/careers> |
| Wayfair | 检索结果 | 检索确认官方职位与申请页均在官网自建站wayfair.com/careers；申请虽经Greenhouse，但公开board API（wayfair、trackinglink）均返回404 | <https://www.wayfair.com/careers/jobs> |
| DoorDash | 官网/官方页面 | 官方招聘门户未暴露可解析的Greenhouse board/API | <https://careers.doordash.com/> |
| HCA Healthcare | 检索结果 | 检索确认美国官方职位发布在自有招聘站careers.hcahealthcare.com，含2026年12月职位；该站对自动访问返回403，不绕过；检索到的Workday board仅含英国职位，未采用 | <https://careers.hcahealthcare.com/search/jobs> |
| McGill University Health Centre | 官网/官方页面 | 官网招聘页链接自建职位站carrieres.cusm.ca | <https://carrieres.cusm.ca/> |
| Laurentian Bank | 官网/官方页面 | 官方招聘站为自有域名职位页，未见受支持board | <https://jobs.banquelaurentienne.ca/en> |
| Home Hardware | 检索结果 | 检索确认职位发布于官网自建职位页 | <https://www.homehardware.ca/en/careers> |
| White Spot | 官网/官方页面 | 官网自建职位页 | <https://www.whitespot.ca/careers/open-positions> |
| The Keg | 官网/官方页面 | 官网自建职位及申请页 | <https://thekeg.com/en/careers/apply-now> |
| Silver Hotel Group | 官网/官方页面 | 官网自建申请页并链接Indeed | <https://silverhotelgroup.com/careers/> |
| AMD | 官网/官方页面 | 原iCIMS门户声明已迁至careers.amd.com，官网为自有域名职位站 | <https://careers.amd.com/> |
| SAP | 官网/官方页面 | 官网自有职位站，未见受支持board | <https://jobs.sap.com/> |
| Docusign | 官网/官方页面 | 官网career入口跳转自定义招聘平台 | <https://careers.docusign.com/> |
| Arolytics | 官网/官方页面 | 官网自建职位页，通过邮件申请；当前1个职位 | <https://www.arolytics.com/careers> |
| Klipfolio | 官网/官方页面 | 官网自建职位页，通过邮件申请；当前无公开职位 | <https://www.klipfolio.com/about/careers> |

### Phenom（20）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| RBC | 仅记平台名 | 平台：Phenom | <https://jobs.rbc.com/ca/en> |
| BMO | 仅记平台名 | 平台：Phenom | <https://jobs.bmo.com/ca/en> |
| CVS Health | 仅记平台名 | 平台：Phenom | <https://jobs.cvshealth.com/> |
| GE Aerospace | 仅记平台名 | 平台：Phenom | <https://careers.geaerospace.com/> |
| Bell | 仅记平台名 | 平台：Phenom People | <https://jobs.bell.ca/> |
| PNC Financial Services | 仅记平台名 | 平台：Phenom People | <https://careers.pnc.com/> |
| Franklin Templeton | 仅记平台名 | 平台：Phenom People | <https://careers.franklintempleton.com/> |
| Fiserv | 仅记平台名 | 平台：Phenom People | <https://careers.fiserv.com/> |
| Cisco | 官网/官方页面 | 官网招聘站由Phenom People提供 | <https://careers.cisco.com/global/en> |
| OpenText | 仅记平台名 | 平台：Phenom People | <https://careers.opentext.com/us/en> |
| Four Seasons | 官网/官方页面 | 官网招聘站由Phenom People提供 | <https://careers.fourseasons.com/us/en> |
| Dollar Tree | 官网/官方页面 | 官网招聘页使用Phenom | <https://careers.dollartree.com> |
| Air Canada | 官网/官方页面 | 官网招聘站由Phenom People提供 | <https://careers.aircanada.com/ca/en> |
| Zimmer Biomet | 官网/官方页面 | 官方招聘站由Phenom提供 | <https://careers.zimmerbiomet.com/> |
| ABB | 官网/官方页面 | 官方招聘站由Phenom提供 | <https://careers.abb/global/en> |
| DHL | 官网/官方页面 | 官方招聘站由Phenom提供 | <https://careers.dhl.com/global/en> |
| AXA | 官网/官方页面 | 官方隐私声明确认招聘平台由Phenom People提供 | <https://careers.axa.com/> |
| Hewlett Packard Enterprise | 仅记平台名 | 平台：Phenom People | <https://careers.hpe.com/> |
| Juniper Networks | 仅记平台名 | 已并入HPE，职位位于HPE招聘站，平台：Phenom People | <https://careers.hpe.com/us/en/hpe-juniper-networking-jobs> |
| Bechtel | 官网/官方页面 | 官方招聘站由Phenom提供 | <https://jobs.bechtel.com/> |

### iCIMS（13）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| General Motors | 官网/官方页面 | 官网招聘站使用iCIMS | <https://search-careers.gm.com/> |
| Atlassian | 仅记平台名 | 平台：iCIMS | <https://www.atlassian.com/company/careers/all-jobs> |
| Kinaxis | 检索结果 | 检索确认官方职位位于iCIMS | <https://careers-kinaxis.icims.com/jobs/intro> |
| Johns Hopkins Medicine | 检索结果 | 检索确认官方职位位于iCIMS | <https://careers.jhu.edu/> |
| Fraser Health | 官网/官方页面 | 官方申请指南指向iCIMS门户 | <https://careers.fraserhealth.ca/> |
| KPMG Canada | 官网/官方页面 | 官网招聘页内嵌iCIMS组件 | <https://kpmg.com/ca/en/careers.html> |
| Trimac Transportation | 检索结果 | 检索确认官方职位位于iCIMS | <https://careers-trimac.icims.com/> |
| FUJIFILM Healthcare Americas | 检索结果 | 检索确认美国职位位于iCIMS | <https://hca.fujifilm.com/careers> |
| Canada Life | 检索结果 | 检索确认官方职位位于iCIMS | <https://careers.canadalife.com/> |
| Mackenzie Investments | 检索结果 | 检索确认官方职位位于iCIMS | <https://careersen-mackenzieinvestments.icims.com/jobs> |
| Boston Pizza | 检索结果 | 检索确认官方职位位于iCIMS | <https://jobs.bostonpizza.com> |
| Arm | 仅记平台名 | 平台：iCIMS | <https://careers.arm.com/> |
| SAS Institute | 官网/官方页面 | 官网FAQ确认职位位于iCIMS | <https://careers.sas.com/> |

### Avature（12）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| MetLife | 官网/官方页面 | 官方招聘隐私声明确认投递使用Avature | <https://jobs.metlife.com/> |
| National Bank of Canada | 官网/官方页面 | 官方招聘站由Avature提供；含2025年3月1日并入的Canadian Western Bank | <https://emplois.bnc.ca/en_CA/careers> |
| IBM | 网址格式 | 官方招聘站careers.ibm.com，URL格式为Avature | <https://www.ibm.com/careers/search> |
| ServiceNow | 官网/官方页面 | 官网职位申请链接进入Avature；旧SmartRecruiters board仅余1个职位 | <https://careers.servicenow.com/jobs/> |
| lululemon | 官网/官方页面 | 官网招聘页使用Avature | <https://careers.lululemon.com/> |
| Siemens | 官网/官方页面 | 官方招聘站由Avature提供 | <https://jobs.siemens.com/en_US/externaljobs/redirect> |
| Jacobs | 官网/官方页面 | 官方招聘隐私声明确认候选人账户位于Avature | <https://careers.jacobs.com/> |
| UCLA Health | 检索结果 | 检索确认官方职位位于Avature | <https://www.uclahealth.org/careers> |
| PIMCO | 检索结果 | 检索确认官方职位位于Avature | <https://careers.pimco.com/> |
| Lenovo | 官网/官方页面 | 官方招聘站由Avature提供 | <https://jobs.lenovo.com/> |
| Epic Systems | 官网/官方页面 | 官方招聘站链接Avature | <https://careers.epic.com/> |
| Confluent | 官网/官方页面 | 官网招聘域名跳转IBM career search | <https://careers.confluent.io/> |

### Eightfold（11）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Microsoft | 官网/官方页面 | 官方招聘站跳转Eightfold | <https://careers.microsoft.com/> |
| Twilio | 官网/官方页面 | 官网招聘站使用Eightfold；当前解析器不支持 | <https://jobs.twilio.com/careers> |
| Starbucks | 官网/官方页面 | 官网招聘站使用Eightfold | <https://apply.starbucks.com/careers> |
| Boston Scientific | 官网/官方页面 | 官方招聘站域名即Eightfold | <https://bostonscientific.eightfold.ai/careers> |
| Dexcom | 官网/官方页面 | 官方招聘站由Eightfold提供 | <https://careers.dexcom.com/careers> |
| ATB Financial | 网址格式 | 官网链接careers.atb.com，职位URL格式为Eightfold | <https://careers.atb.com/careers> |
| NetApp | 官网/官方页面 | 官方招聘站链接Eightfold | <https://careers.netapp.com/> |
| Eaton | 官网/官方页面 | 官网招聘站使用Eightfold | <https://eaton.eightfold.ai/careers> |
| Ericsson | 官网/官方页面 | 官网招聘站使用Eightfold | <https://jobs.ericsson.com/careers> |
| Fluor | 官网/官方页面 | 官网招聘页使用Eightfold | <https://www.fluor.com/careers> |
| Arcadis | 官网/官方页面 | 官网招聘站使用Eightfold | <https://jobs.arcadis.com/careers> |

### Oracle Taleo（7）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| UnitedHealth Group | 仅记平台名 | 平台：Oracle Taleo | <https://careers.unitedhealthgroup.com/> |
| Hyatt | 官网/官方页面 | 官方招聘站配置指向Oracle Taleo | <https://careers.hyatt.com/> |
| Alberta Health Services | 官网/官方页面 | 官方招聘站链接Taleo | <https://careers.albertahealthservices.ca/> |
| Dassault Systèmes | 官网/官方页面 | 官网职位投递链接指向Taleo | <https://www.3ds.com/careers/jobs> |
| Burns & McDonnell | 检索结果 | 检索确认官方职位位于Taleo | <https://www.burnsmcd.com/careers> |
| Tetra Tech | 检索结果 | 检索确认官方职位位于Taleo | <https://www.tetratech.com/careers/> |
| HDR | 官网/官方页面 | 官网招聘页链接Taleo | <https://www.hdrinc.com/careers> |

### UKG / UltiPro（7）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Vancity | 官网/官方页面 | 官方Vancity Careers招聘板位于UKG/UltiPro，已打开确认 | <https://recruiting.ultipro.com/VAN5000VCSCU/JobBoard/a46cbdaa-ca2c-49b6-8d2b-e0ceaafa0e25/> |
| Meridian | 检索结果 | 检索确认官方职位位于UKG/UltiPro | <https://www.meridiancu.ca/about-meridian/careers-at-meridian> |
| Co‑operators | 官网/官方页面 | 官网招聘入口跳转UKG Pro/UltiPro | <https://recruiting.ultipro.com/COO5000COOP/JobBoard/163383cc-cbae-4201-956e-c5e437bbfeb3/> |
| Groupe Germain | 官网/官方页面 | 官网招聘页链接UKG/UltiPro | <https://www.germainhotels.com/en/careers> |
| InnVest Hotels | 官网/官方页面 | 官网招聘页innvesthotels.com/careers跳转UKG/UltiPro；旧Workable board当前为0个职位，未采用 | <https://recruiting.ultipro.ca/INN5003IVHG/JobBoard/33f54055-5e8b-4629-84fb-f532112f562a/> |
| Wajax | 检索结果 | 检索确认官方职位位于UKG/UltiPro | <https://www.wajax.com/careers/> |
| R.J. Burnside | 官网/官方页面 | 官网职业页链接UKG Pro/UltiPro招聘板 | <https://recruiting.ultipro.ca/RJB5000RJB/JobBoard/97e4b211-71fc-4d15-a97b-b11737d9764d/> |

### Workday（robots禁止）（5）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| eBay | 官网/官方页面 | 不支持自动抓取；官方主职位板使用Workday，其robots.txt禁止自动访问，不探测、不绕过；robots仅允许子公司TCGplayer的board，不代表eBay，未采用 | <https://careers.ebayinc.com/> |
| Verizon | 检索结果 | 检索确认官方招聘站为mycareer.verizon.com；旧Workday职位板verizon-careers的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 | <https://mycareer.verizon.com/> |
| T-Mobile | 官网/官方页面 | 官网招聘站的申请链接指向Workday；该Workday职位板External的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 | <https://careers.t-mobile.com/> |
| Thermo Fisher Scientific | 检索结果 | 检索确认官方招聘站为jobs.thermofisher.com；旧Workday职位板ThermoFisherCareers的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 | <https://jobs.thermofisher.com/> |
| Zoom | 检索结果 | 检索确认官方招聘站为careers.zoom.us；旧Workday职位板Zoom的robots.txt现禁止自动访问，不探测、不绕过，已撤下直链 | <https://careers.zoom.us/> |

### 多平台并用（5）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Kaiser Permanente | 官网/官方页面 | 官网招聘页使用Avature/TalentBrew/Taleo | <https://www.kaiserpermanente.org/careers> |
| L’Oréal | 网址格式 | 官网Radancy职位站；申请入口URL格式为Avature | <https://careers.loreal.com/en_US> |
| Schroders | 官网/官方页面 | 官方招聘页使用Oracle/SAP平台 | <https://careers.schroders.com/> |
| Recipe Unlimited | 检索结果 | 检索到官方职位位于iCIMS及Dayforce，均不受支持 | <https://www.recipeunlimited.com/careers/> |
| Fujitsu | 检索结果 | 按地区分站，检索到美国为Taleo、德国为Oracle Cloud HCM | <https://global.fujitsu/en-global/careers> |

### 无公开职位板（5）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Fairfax Financial | 官网/官方页面 | 官网声明不通过在线招聘网站发布职位，无公开职位板 | <https://www.fairfax.ca/employment/> |
| IGM Financial | 官网/官方页面 | 官网说明职位分别发布于IG Wealth Management及Mackenzie Investments招聘站，无独立board | <https://www.igmfinancial.com/en/careers.html> |
| DAVIDsTEA | 官网/官方页面 | 官网招聘页仅提供邮箱投递 | <https://davidstea.com/pages/careers> |
| Osmow's | 官网/官方页面 | 官网招聘页仅链接Indeed | <https://osmows.com/careers> |
| Certn | 官网/官方页面 | 无独立board；官网职位经招聘机构Highlight TA与其他公司共用的Ashby board发布 | <https://certn.co/careers/> |

### ADP Workforce Now（4）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Leon's | 官网/官方页面 | 官网招聘页链接ADP Workforce Now | <https://careers.leons.ca/> |
| The Brick | 官网/官方页面 | 官网招聘页链接ADP Workforce Now | <https://www.thebrick.com/pages/careers-home> |
| Pizza Pizza | 官网/官方页面 | 官网招聘页链接ADP Workforce Now | <https://www.pizzapizza.ca/company/careers/> |
| Mary Brown's | 官网/官方页面 | 官网招聘页链接ADP Workforce Now | <https://marybrowns.com/careers> |

### Dayforce（3）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Moxies | 检索结果 | 检索确认官方职位位于母公司Northland的Dayforce | <https://jobs.dayforcehcm.com/northlandproperties/MOXIES> |
| Purdys Chocolatier | 检索结果 | 检索确认官方职位位于Dayforce | <https://jobs.dayforcehcm.com/purdys/candidateportal> |
| Coast Hotels | 官网/官方页面 | 官网招聘页链接Dayforce | <https://www.coasthotels.com/careers> |

### JazzHR（3）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Choices Markets | 官网/官方页面 | 官网招聘页链接JazzHR | <https://choicesmarkets.applytojob.com/apply/jobs/> |
| Symend | 官网/官方页面 | 官网招聘页嵌入JazzHR | <https://www.symend.com/company/careers> |
| Mappedin | 检索结果 | 检索确认投递系统为JazzHR；官网明示当前无公开职位 | <https://www.mappedin.com/careers/> |

### Jobvite（3）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| BioMarin Pharmaceutical | 官网/官方页面 | 官网招聘页引用Jobvite | <https://www.biomarin.com/careers/> |
| Longo's | 检索结果 | 检索确认官方职位位于Jobvite | <https://jobs.jobvite.com/longos/jobs> |
| Nutanix | 官网/官方页面 | 官网职位申请链接进入Jobvite | <https://careers.nutanix.com/en/jobs/> |

### Radancy / TalentBrew（3）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Chipotle | 官网/官方页面 | 官网招聘站使用TalentBrew | <https://jobs.chipotle.com/> |
| Munich Re | 官网/官方页面 | 官网Radancy职位站；抽查的ERGO职位投递至Umantis | <https://careers.munichre.com/> |
| Charter Communications（Spectrum） | 官网/官方页面 | 官网Radancy职位站；投递链接指向自有域名talent.spectrum.com | <https://jobs.spectrum.com/> |

### Rippling（3）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Booster Juice | 官网/官方页面 | 官网招聘页链接Rippling | <https://ats.rippling.com/booster-juice-corporate-office/jobs> |
| Cozey | 检索结果 | 检索确认官方职位位于Rippling | <https://ats.rippling.com/cozey/jobs> |
| nesto | 官网/官方页面 | 官网招聘页链接Rippling | <https://ats.rippling.com/nesto/jobs> |

### Breezy HR（2）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Black & McDonald | 官网/官方页面 | 官网招聘页链接Breezy HR | <https://black-mcdonald-limited.breezy.hr/> |
| Unito | 官网/官方页面 | 官网职位链接进入Breezy HR | <https://unito.io/careers/> |

### Gem（2）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Blue J | 官网/官方页面 | 官网招聘页链接Gem | <https://jobs.gem.com/blue-j> |
| Axonify | 官网/官方页面 | 官网职业页直链GEM招聘门户 | <https://jobs.gem.com/axonify> |

### Paradox / McHire（2）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Loblaw | 官网/官方页面 | 官网职位页由Paradox提供；旧Workday board当前为0个职位 | <https://careers.loblaw.ca/> |
| McDonald’s | 仅记平台名 | 餐厅职位位于Paradox的McHire；总部职位系统未确认，SmartRecruiters同名board仅3个墨西哥职位，未采用 | <https://careers.mcdonalds.com/> |

### Push Operations（2）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Earls Kitchen + Bar | 官网/官方页面 | 官网职位链接进入Push Operations | <https://earls.ca/openings/> |
| Cactus Club Cafe | 官网/官方页面 | 官网职位链接进入Push Operations | <https://www.cactusclubcafe.com/hiring/> |

### Attrax（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Fairmont Hotels & Resorts | 仅记平台名 | 平台：Accor Attrax | <https://careers.accor.com> |

### CATS（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| North West Company | 官网/官方页面 | 官方招聘站由CATS提供 | <https://jobs.northwest.ca/careers/100898> |

### CareerPlug（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| London Drugs | 检索结果 | 检索到官方公告指明招聘站为CareerPlug | <https://london-drugs-limited-jobs.careerplug.com/> |

### Clinch Talent（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Etsy | 官网/官方页面 | 官网招聘站使用Clinch Talent | <https://careers.etsy.com/> |

### Collage（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| RVezy | 官网/官方页面 | 官方Collage招聘板已打开，列有3个职位 | <https://secure.collage.co/jobs/rvezy> |

### DirectEmployers / NLX（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Stantec | 官网/官方页面 | 官方招聘站stantec.jobs由DirectEmployers/NLX提供 | <https://stantec.jobs/> |

### HiBob（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| Helcim | 官网/官方页面 | 官网职业页链接HiBob招聘门户 | <https://helcim.careers.hibob.com/> |

### Njoyn（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| CGI | 官网/官方页面 | 官网招聘页链接Njoyn | <https://www.cgi.com/en/careers> |

### VidCruiter（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| RONA | 官网/官方页面 | 官方职位站由VidCruiter提供 | <https://jobs.ronainc.ca/> |

### Workday（自定义主机）（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| GFL Environmental | 官网/官方页面 | 官网招聘页使用Workday自定义主机 | <https://careers.gflenv.com/> |

### hiringplatform.ca（1）

| 公司 | 证据类型 | 证据摘要 | 官方链接 |
|---|---|---|---|
| St-Hubert | 官网/官方页面 | 官方招聘站的职位申请链接指向hiringplatform.ca；旧SmartRecruiters board GroupeSt-Hubert当前为0个职位，未采用 | <https://careers.st-hubert.com/en/> |
