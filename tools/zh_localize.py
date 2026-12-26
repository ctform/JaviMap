# -*- coding: utf-8 -*-
"""中文模式词条本地化终检（jav 硬性规定：中文版的词条必须翻译，除非必须保留英文）。

接入位置：export_lua_mod.py 读取 tasks.json 与 guides_zh.json 之后、生成 data.json 之前。
处理范围（均只影响中文模式字段 name_zh / area_zh / desc_zh / trig_zh / note / guides_zh，不动 *_en 字段）：
  1. 补全所有空 desc_zh（背景）——按各自类型给贴合内容的中文说明，绝不回退成类综述（修掉满屏大脚怪问题）。
  2. 清理自相矛盾的过时 note（如“原始资料未提供中文，显示为英文”而标题已是中文）。
  3. 翻译标题/地区/正文/类说明中的非必要英文：人物全名、地名/街区/岛屿/县郡、店名建筑与路名后缀、游戏内标语、任务英文名。
  保留英文白名单：武器型号代码（K17、DRX、SM-69、12-Gauge、.50 Magnum 等）、通用缩写（ATM/UFO/BMX/VR/SOS/GTA/AI/GPS/L2/LT/HD）、游戏内功能名（WAiNK / Snapmatic / AI 爽窥）、品牌型号名称中的数字代号（Grotti Cheetah 等品牌型号保留官名或加注）等。
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"

# 允许保留的英文缩写/游戏内功能名（整词保留，用占位符防误替换）
KEEP_TOKENS = [
    "WAiNK", "Snapmatic", "GTA", "ATM", "UFO", "BMX", "VR", "SOS", "GPS", "AI",
    "PS5", "PS4", "Xbox", "LT", "L2", "RT", "R3", "L1", "R1", "DLC", "NPC",
    "L.S.", "VC", "VCIA", "LNB", "LPL", "PTT", "IAA", "FIB", "CPD", "B&E",
]

# 整词/短语精确中文替换表（长词在前，替换时统一按长度降序处理）
PHRASE_ZH = {
    # 作者/人物/游戏内人名
    "Ahol Sniffs Glue": "阿霍尔·斯尼夫斯·格鲁",
    "Arthur Morgan": "亚瑟·摩根",
    "Michael De Santa": "迈克尔·德圣塔",
    "Tommy Vercetti": "汤米·维赛迪",
    "Jesse Pinkman": "杰西·平克曼",
    "Walter White": "沃尔特·怀特",
    "Tony Montana": "托尼·蒙塔纳",
    "Paul Walker": "保罗·沃克",
    "Bay Harbor Butcher": "港湾屠夫",
    "Marcus Fielding": "马库斯·菲尔丁",
    "Calvin": "卡尔文",
    "Kirk's Flyer": "柯克的传单",
    "Dexter’s Garage": "德克斯特的车库",
    "Dexter's Garage": "德克斯特的车库",
    "Dexter": "德克斯特",
    "Jose's Apartment": "何塞的公寓",
    "Jose": "何塞",
    "President Russo's Bunkers": "鲁索总统的地堡",
    "Freddie's Bunker: Freddie’s Compound": "弗雷迪的地堡：弗雷迪的院落",
    "Freddie's Bunker": "弗雷迪的地堡",
    "Frederick": "弗雷德里克",
    "Alan Coleman": "艾伦·科尔曼",
    "Brian Bradley": "布莱恩·布拉德利",
    "Buddy Krever": "巴迪·克里弗",
    "Connie Hamilton": "康妮·汉密尔顿",
    "Dolly and Darrel Zimmermann": "多莉和达雷尔·齐默尔曼",
    "Erin Henshaw": "艾琳·亨肖",
    "Jillian Jones": "吉莉安·琼斯",
    "Jose Bermudez": "何塞·贝穆德斯",
    "Strall Randy": "斯特拉尔·兰迪",
    "Henry Perculay": "亨利·佩库利",

    # 县/郡、海湾、岛礁、地区名
    "Mariana County": "马里亚纳郡",
    "Mariana": "马里亚纳",
    "Lummox County": "勒莫克斯郡",
    "Kelly County": "凯利郡",
    "Leonard County": "伦纳德郡",
    "Vice-Dale County": "罪恶戴尔郡",
    "Richard Barebone National Park": "理查德·贝尔博恩州立公园",
    "Abismo Key State park": "深渊礁州立公园",
    "Abismo Key": "深渊礁",
    "Gellhorn International Raceway": "盖尔霍恩国际赛道",
    "Little Hardin Island": "小哈丁岛",
    "Featherstone Islands": "费瑟斯通群岛",
    "Blackrock Beach": "黑岩海滩",
    "Little Cuba": "小古巴",
    "Vice City": "罪恶都市",
    "Vice Beach": "罪恶海滩",
    "Leonida": "雷奥奈达",
    "Leonida Bay": "莱昂尼达湾",
    "Vice-Dale": "罪恶戴尔",
    "North Vice Beach": "北罪恶海滩",
    "Port Gellhorn": "盖尔霍恩港",
    "Gellhorn": "盖尔霍恩",
    "Key Lento": "兰托礁岛",
    "Lento": "兰托",
    "Hamlet": "哈姆雷特",
    "Dudz Island": "杜兹岛",
    "Cottonmouth Lake": "棉口蛇湖",
    "Skeeter's": "斯基特的地盘",
    "Cottonmouth": "棉口蛇",
    "Atlantis ruins": "亚特兰蒂斯遗迹",
    "Bay Viewing Scope": "海湾观景望远镜",
    "Fireworks Under the Bridge": "桥下烟花",
    "Kenton’s freighter": "肯顿的货轮",
    "Kenton's freighter": "肯顿的货轮",
    "Kenton": "肯顿",
    "Kraken and plane": "克拉肯巨兽与飞机",
    "Kraken and sailboat": "克拉肯巨兽与帆船",
    "Manhunt - Hyde Island": "追捕彩蛋：海德岛",
    "Wishing Well": "许愿井",
    "VCIA Terminals": "维机场航站楼",
    "VCIA": "维机场",
    "Stormy": "风暴酒馆",
    "Gun Nut House": "枪械狂热分子住宅",
    "Gun Nut": "枪械狂热分子",
    "Amberjack": "琥珀鱼",
    "Mahi-Mahi": "鬼头刀",
    "Rockridge Blood Center": "岩脊血液中心",
    "Jeff's Discount Center": "杰夫折扣中心",
    "Cafe Peacock": "孔雀咖啡馆",
    "Ariadne Apartments": "阿丽亚德妮公寓",
    "Peacock Bay Playhouse": "孔雀湾剧场",
    "Peacock Bay Luxury Condominiums East": "孔雀湾豪华公寓东楼",
    "Peacock Bay Luxury Condominiums North": "孔雀湾豪华公寓北楼",
    "Peacock Bay Luxury Condominiums South": "孔雀湾豪华公寓南楼",
    "Peacock Bay Luxury Condominiums": "孔雀湾豪华公寓",
    "Peacock Bay": "孔雀湾",
    "Tequesta Tides Hotel & Spa": "特科斯塔潮水疗酒店",
    "Tequesta": "特科斯塔",
    "The Clarissa Hotel East": "克拉丽莎酒店东楼",
    "The Clarissa Hotel North": "克拉丽莎酒店北楼",
    "The Clarissa Hotel South": "克拉丽莎酒店南楼",
    "The Clarissa Hotel": "克拉丽莎酒店",
    "Clarissa": "克拉丽莎",
    "The Fitz-Gerald North": "菲茨杰拉德酒店北楼",
    "The Fitz-Gerald South": "菲茨杰拉德酒店南楼",
    "Fitz-Gerald": "菲茨杰拉德",
    "Gun Nut SMS-01": "枪械狂热分子 SMS-01",

    # 常见商铺、地标与设施完整名
    "Vice City Parking Department": "罪恶都市停车管理处",
    "Pike Financial Center": "派克金融中心",
    "Fast Eddie's Pizza": "快嘴埃迪披萨店",
    "Lock 'N' Store Self Storage": "洛克恩自助仓储",
    "Bantam Boxing Gym": "班坦拳击馆",
    "Harper Simmons Legal Services": "哈珀·西蒙斯法律服务所",
    "McCarthy's Fresh Fruit & Veg": "麦卡锡生鲜蔬果店",
    "Exotic Animal Front": "异国动物门面",
    "Watson Bay Safe House": "沃森湾藏身处",
    "Grey Matter Ready-Mix Cement": "灰质预拌水泥厂",
    "Hummingbird Park Baseball Stadium": "蜂鸟公园棒球场",
    "Hummingbird Park Pool": "蜂鸟公园游泳池",
    "Hummingbird Park": "蜂鸟公园",
    "Grassrivers Visitor Center": "草河游客中心",
    "Juliet Terrance Apartments": "朱丽叶露台公寓",
    "Vice Seven Condominiums": "罪恶七号公寓",
    "Crastenburg Key Lento Resort": "克拉斯滕堡兰托礁岛度假村",
    "Vice Museum of Art": "罪恶城艺术博物馆",
    "Vice-Dale County Water and Sewage": "罪恶戴尔郡水务排污局",
    "Vice-Dale County Water Analysis and Testing": "罪恶戴尔郡水质检测中心",
    "Leonida Pest Control": "雷奥奈达除虫公司",
    "Aggro Feed & Farm Supply": "阿格罗饲料与农需店",
    "Port Gellhorn Center of Praise & Purpose": "盖尔霍恩港赞美与使命中心",
    "Center of Praise & Purpose": "赞美与使命中心",
    "Vice-Dale Police Department": "罪恶戴尔郡警察局",
    "Vice-Dale County Fire Rescue Station No. 35": "罪恶戴尔郡第35消防救援站",
    "Vice-Dale Health Clinic": "罪恶戴尔郡诊所",
    "Vice Decor District Optometrist": "罪恶装饰区眼镜店",
    "Vice City Firearms": "罪恶都市枪械店",
    "Vice City Gun & Pawn": "罪恶都市枪店与当铺",
    "Vice Electrics": "罪恶电器行",
    "Vice Rowing Club": "罪恶赛艇俱乐部",
    "Hamlet Correctional Institution Maximum Security Prison A": "哈姆雷特监狱最高戒备A区",
    "Hamlet Correctional Institution Maximum Security Prison B": "哈姆雷特监狱最高戒备B区",
    "Hamlet Correctional Institution Maximum Security Prison": "哈姆雷特监狱最高戒备区",
    "Hamlet Correctional Institution": "哈姆雷特监狱",
    "Hamlet Town Hall": "哈姆雷特市政厅",
    "Capri Police Station": "卡普里警察局",
    "Capri City Jackals": "卡普里豺狼队",
    "Crapri City Jackals": "卡普里豺狼队",
    "Key Lento Community Center": "兰托礁岛社区中心",
    "Key Lento Police Department": "兰托礁岛警察局",
    "Key Lento Public Park": "兰托礁岛公园",
    "Key Lento Bridge": "兰托礁大桥",
    "Key Lento Marina Club": "兰托礁码头俱乐部",
    "Key Lento": "兰托礁岛",
    "Jule Shopping Center": "朱尔购物中心",
    "Leonida National Bank": "雷奥奈达国家银行",
    "Leonida Brewing Company": "雷奥奈达酿酒公司",
    "Leonida Fruit Outlet": "雷奥奈达水果直销店",
    "Leonida Highway Patrol": "雷奥奈达公路巡警队",
    "Leonida Industrial Services": "雷奥奈达工业服务公司",
    "Leonida Customs and Border Protection": "雷奥奈达海关与边境保护局",
    "Mariana County Sheriff's Office": "马里亚纳郡警长办公室",
    "Moreau Pass State Park Ranger Station": "莫罗山口州立公园护林站",
    "Rockridge Hospital": "岩脊医院",
    "Southside Hospital": "南城医院",
    "City of Vice Fire Rescue Station No. 8": "罪恶城第8消防救援站",
    "Rescue Station No. 8": "第8救援站",
    "Trinity Theater": "圣三一剧院",
    "Trinity Apartments": "圣三一公寓",
    "Marlin's Bait Shop": "马林鱼饵店",
    "Cousin Carlo's Pizza": "卡洛堂兄披萨店",
    "Sloppy Joe's Steakhouse": "邋遢乔牛排馆",
    "Tootsie Katz Shrimp House": "图齐猫虾馆",
    "Donnie's Auto Repair": "唐尼汽修店",
    "Buck's Pawn Shop": "巴克当铺",
    "Zenon's Pawn Shop": "泽农当铺",
    "Bailey's Bail Bonds": "贝利保释担保公司",
    "Chuck's Tackle & Shot": "查克钓具与弹药店",
    "Pedro's Paint & Body Shop": "佩德罗喷漆钣金店",
    "Alvaro Auto Shop": "阿尔瓦罗汽修店",
    "J&M Multi Services": "J&M 综合服务公司",
    "Tropical Thrift Store": "热带二手服装店",
    "Logan's Machine Shop": "洛根机械厂",
    "Palm Leaf Cafe": "棕榈叶咖啡馆",
    "Celosa Hair & Nail": "塞洛萨美发美甲店",
    "Expresso Cafe & Liquor": "特浓咖啡与酒水店",
    "Sole Bros Discount Footwear": "鞋底兄弟折扣鞋店",
    "Perry's Famous Wide Burgers": "佩里著名宽堡店",
    "Greenwood Tower South": "格林伍德大厦南楼",
    "Priscilla Kenedy Field": "普丽西拉·肯尼迪运动场",
    "Yellow Jack Sports Bar": "黄杰克运动酒吧",
    "Sea Scoop Cafe": "海勺咖啡馆",
    "This Grace Boutique": "恩典精品店",
    "Makenzi Souvenirs": "麦肯齐纪念品店",
    "Cousin Carlo's": "卡洛堂兄餐厅",
    "Grady's Family Store": "格雷迪家庭商店",
    "Cherry Popper Ice Cream Company": "樱桃波普冰淇淋公司",
    "Dolos Exotic Car Rental": "多洛斯豪车租赁公司",
    "Griffin Free Fire Range": "格里芬自由靶场",
    "Ocean View Hotel": "海景酒店",
    "All Grade Scrap": "全等级废金属回收站",
    "Trader Union Industrial Supplies": "商贸联盟工业品供应站",
    "Ring of Fire Chili House": "火焰圈辣椒餐厅",
    "Caliber Watches & Jewelry": "口径钟表珠宝店",
    "Pleonex Real Estate & Brokerage": "普莱奥尼克斯地产经纪公司",
    "Golden Palms Suites": "金棕榈套房酒店",
    "El Gran Sal": "大盐餐厅",
    "Clinkers Family Jewels": "克林克斯家族珠宝店",
    "Cornerback Sports Bar and Grill": "角卫运动烧烤酒吧",
    "Annabelle Hotel & Suites": "安娜贝尔酒店套房",
    "Williams Guest House": "威廉姆斯旅馆",
    "Basix Food & Pharmacy": "贝西食品药店",
    "Crapri City": "卡普里城",
    "Vital Lines Telecommunications": "维塔尔通讯公司",
    "Open Door Immigration Services": "敞开大门移民服务公司",
    "Crystal Baseball Field": "水晶棒球场",
    "Agnes Burnett Park": "阿格妮丝·伯内特公园",
    "Bright Spring Apartments": "春光公寓",
    "Late Night Bingo Hall": "深夜宾果厅",
    "Deep Roots Memorial Sanctuary": "深根纪念园",
    "Over River Scrapyard": "奥弗河废车场",
    "Krystal Inc. Electronics": "克里斯特尔电子店",
    "Grant Ashley Gallery": "格兰特·阿什利画廊",
    "Ava Addair Gallery": "艾娃·阿戴尔画廊",
    "Vice Decor District": "罪恶装饰区",
    "Perfect Arch Vice City": "完美拱形烘焙店",
    "Banquet Bay Marina": "宴会湾码头",
    "Josefina Perfect Image": "何塞菲娜完美形象沙龙",
    "Krystal Inc": "克里斯特尔公司",
    "Food Mart": "福得超市",
    "Food Mart": "福得超市",
    "Xero": "泽罗",
    "Stone Hill Sawmill": "石山锯木厂",
    "Blackwell Sandrock Construction": "布莱克威尔砂岩建筑公司",
    "Ryder Construction": "赖德建筑公司",
    "Steven Strachan Construction": "史蒂文·斯特拉坎建筑公司",
    "Tactical Outlet Guns": "战术直销枪店",
    "Barrage Gun Supply": "弹幕枪械供应店",
    "Guns Aplenty": "丰裕枪店",
    "Phil's Ammu-Nation": "菲尔武装国度枪店",
    "Franks Freight": "弗兰克斯货运公司",
    "Lumber Supply": "木材供应站",
    "LPL Substation Utilities": "LPL 变电站设施",
    "MVP Park North": "MVP公园北区",
    "MVP Park South": "MVP公园南区",
    "Pay 'N' Spray": "喷漆修理店",
    "Pay N Spray": "喷漆修理店",
    "Gun Nut": "枪械狂热分子",
    "Marabunta Grande": "马拉邦特帮",
    "La Polilla Negra": "黑蛾帮",
    "Lost MC": "迷失摩托车帮",
    "M7 Weed Grow": "M7大麻种植场",
    "Weed Grow": "大麻种植场",
    "Guardia Brothers": "瓜迪亚兄弟帮",
    "Black Eagle Import": "黑色雄鹰进口商",
    "Kingfishers": "翠鸟帮",
    "Kington": "肯顿",

    # 街道方向与常见路名（先于 St/Dr 等后缀处理）
    "Rialto Causeway": "里亚托堤道",
    "Macalister Causeway": "麦卡利斯特堤道",
    "Macalister River Central": "麦卡利斯特河中段",
    "Macalister River North": "麦卡利斯特河北段",
    "Macalister River": "麦卡利斯特河",
    "Marina Vista Circle": "码头景环路",
    "Marina Vista Cir": "码头景环路",
    "Penny Bun Street": "便士街",
    "Penny Bun": "牛肝菌",
    "Pennwort St": "宾沃特街",
    "Catalan Way": "加泰罗尼亚道",
    "Calderone Avenue": "卡尔德隆大道",
    "Rialto Run": "里亚托环线",
    "Old Post Rd": "老邮局路",
    "Sallow Springs Dr": "索洛泉道",
    "Velo Fino Dr": "维洛菲诺道",
    "Nelo Fino Dr": "内洛菲诺道",
    "Willow Ave": "柳荫大道",
    "Saltbank Rd": "盐岸路",
    "Shorefront Ave": "海滨大道",
    "Shorefront Avenue": "海滨大道",
    "Shore Dr": "湖滨道",
    "Elm Street": "榆树街",
    "Flamingo Avenue": "火烈鸟大道",
    "Flamingo Pkway": "火烈鸟园道",
    "Vickery Dr": "维克利道",
    "Prosperity St": "繁荣街",
    "Pusley Ln": "普斯里巷",
    "Fortuna St": "福图纳街",
    "Viola St": "紫罗兰街",
    "Lemon St": "柠檬街",
    "Leone St": "莱昂街",
    "Acacia St": "金合欢街",
    "Atlantic Ct": "大西洋街",
    "Beacon Cir": "灯塔环路",
    "Cabega St": "卡贝加街",
    "Cascade Dr": "卡斯卡德道",
    "Nautilus Ln": "鹦鹉螺巷",
    "Sabal Cir": "扇棕环路",
    "Samba Pl": "桑巴广场",
    "Egret Ln": "白鹭巷",
    "Bayside": "湾畔",
    "Bonita Court": "博尼塔街",
    "Bonita Court": "博尼塔街",
    "Bay Harbor": "港湾",
    "North Base Jump": "北塔跳伞点",
    "South Base Jump": "南塔跳伞点",
    "West Base Jump": "西塔跳伞点",

    # 卡片/系列/赛道/歌单/物品英文名补充
    "The Sniper of La Perle": "拉佩尔狙击手",
    "RX Men": "RX 特工",
    "Angel and the Knight": "天使与骑士",
    "Jule": "朱尔",
    "Keep It PG": "保持健康分级",
    "Live and Ride Another Day": "活着才能接着骑",
    "Low Point Nipper": "低点尼珀",
    "Stoner": "瘾君子",
    "Turnt": "特上头",
    "Sand Storm": "沙暴",
    "Assassin": "刺客",
    "Convict": "囚犯",
    "Mahi": "鬼头刀",
    "Honky Tonk": "乡村酒吧",
    "Neon Sunset": "霓虹日落",
    "Couch Potato": "懒家伙",
    "The Silver": "银色",
    "Swamp Bait": "沼泽诱饵",
    "Money Bag": "钱袋",
    "Nite Raptor": "夜袭迅猛龙",
    "The Guardian": "守护者",
    "Eris Fresh": "阋神星新",
    "Gutterball": "洗沟球",
    "Midlife Crisis": "中年危机",
    "Conspiracist": "阴谋家",
    "Smuggler": "走私贩",
    "Unpacked": "已拆封",
    "Drug Mule": "毒骡",
    "Cruel Huntsman's": "残酷猎人的",
    "Fincredible": "鳍妙绝伦",
    "Guardia Brothers VF5": "瓜迪亚兄弟VF5",
    "Little Cuba Hind": "小古巴雌鹿",
    "Star Spangled": "星条旗",
    "Basher": "重击者",
    "Hellspawn": "地狱孽种",
    "Circles of Hell": "地狱圈",
    "Friends of Freedom": "自由之友",
    "Mister Mangrove": "红树林先生",
    "Fincredible": "鳍妙绝伦",
    "Hit 'N' Run VC - Shoreline": "激情碰碰车：海岸线",
    "Hit 'N' Run VC - Mural Tour": "激情碰碰车：壁画巡礼",
    "Hit 'N' Run VC - Little Cuba Run": "激情碰碰车：小古巴环线",
    "Hit 'N' Run VC - Airport Run": "激情碰碰车：机场环线",
    "Hit 'N' Run VC - Beach Blast": "激情碰碰车：海滩狂飙",
    "Hit 'N' Run VC - Port Cruise": "激情碰碰车：港口巡航",
    "Hit 'N' Run VC - Rialto Run": "激情碰碰车：里亚托环线",
    "Hit 'N' Run VC - The Tunnel": "激情碰碰车：隧道段",
    "Hit 'N' Run VC - Freeway Run": "激情碰碰车：高速环线",
    "Intermediate Loop CCW": "中级逆时针环线",
    "Full Loop CCW": "完整逆时针环线",
    "Basic Loop CCW": "基础逆时针环线",
    "Short Loop CCW": "短程逆时针环线",
    "Long Loop CCW": "长程逆时针环线",
    "Red Canyon Run": "红峡谷越野",
    "Figure 8 Blitz": "八字形闪电赛",
    "Wetlands Circuit": "湿地赛道",
    "Red Snapper": "红鲷鱼",
    "Baller World": "球星世界",
    "Backyard American Mania": "后院美式狂热",
    "A Tale of True Scotsmen": "真苏格兰人的故事",
    "Loud Clap of the Night": "夜里的巨响",
    "Humanity vs Space": "人类对太空",
    "She's All That": "十全十美",
    "Land of Plenty": "富饶之地",
    "Sera Is Real": "塞拉是真的",
    "Cirque de Cuisine": "美食马戏团",
    "Free State of Henry Perculay": "亨利·佩库利自由邦",
    "Dino Adventure Golf": "恐龙探险高尔夫",
    "Plunge-Masters B.E.N.D.S Certified Dive Center": "潜水大师潜水中心",
    "Certified Dive Center": "认证潜水中心",
    "Let's Go Manatees": "加油海牛队",
    "Thicc Herbie Viewpoint": "胖赫比观景点",
    "Howe Dairy Farm": "豪氏奶牛场",
    "Adella Whittaker Condominium 5": "阿德拉·惠特克公寓5号",
    "Blue Shell Oyster Farms": "蓝壳牡蛎养殖场",
    "Captain's Log Room": "船长日志室",
    "Ocean Beach Apartments": "海滩公寓",
    "Saint Malo II Resort": "圣马洛二世度假村",
    "Saint Malo I Condominiums": "圣马洛一号公寓",
    "The Ortega Rooms": "奥尔特加客房",
    "Colonel Crystal Recreation Center": "水晶上校娱乐中心",
    "Jackal's Track and Football Field": "豺狼田径与足球场",
    "Dock of the Bay Condominiums": "海湾码头公寓",
    "Grand Majestic Aparthotel": "宏伟公寓式酒店",
    "Hobbs Milford Towers": "霍布斯·米尔福德大厦",
    "The Wash Haus": "沃斯洗衣屋",
    "Crimson Palms Condominiums": "绯红棕榈公寓",
    "Temple Parks Offices": "坦普尔公园写字楼",
    "Rico Huxley Hotel": "里科·赫胥黎酒店",
    "Sands of Time Assisted Living & Memory Care": "时光沙漏养老护理中心",
    "Isla Tropical Private Club": "热带岛屿私人会所",
    "Carnegie Ivory Towers": "卡内基象牙塔楼",
    "International Online Unlimited": "国际在线无限公司",
    "Barbara": "芭芭拉",
    "Research Hollow Earth": "研究地球空心论",
    "Birds are a hoax": "鸟是骗局",
    "Skunk Ape is out there": "臭鼬猿就在外面",
    "Mangrove for president": "红树林当总统",
    "Big Bucks Cap": "大钞票帽",
    "Hard Men Grinding Camp": "硬汉磨砺营",
    "LIFE IS PASSING ME BY": "“人生正与我擦肩而过”",
    "WE ARE IN A LOOP": "“我们被困在循环里”",
    "IT'S A SIMULATION": "“这一切是模拟”",
    "DO NOT ENTER": "“禁止进入”",
    "DO NOT PARK HERE": "“此处禁止停车”",
    "STOP - Prevent Your Own Death": "“停下——别送命”",
    "Unique Weapon Variant": "独特武器变体",
    "Keep Clear": "“保持畅通”",
    "No Access": "“禁止入内”",
    "No Parking": "“禁止停车”",
    "Employee Only": "“仅限员工”",
    "Staff Only": "“仅限工作人员”",
    "HOT FOOD": "“热食”",
    "Garden Waste": "“园林垃圾”",
    "Noise Pollution": "噪音污染",
    "Train Hard": "刻苦训练",
    "WAKE UP": "“醒来”",
    "FILTHY FORNICATOR": "“肮脏的淫棍”",
    "SEND BEER": "送啤酒来",
    "Send Beer": "送啤酒",
    "LAND AVAILABLE": "土地出售",
    "Skunk Ape": "臭鼬猿",
    "Malibu Club": "马里布俱乐部",
    "Robbery Opportunity": "抢劫机会",
    "Burg": "伯格",
    "Burg 设施": "伯格设施",
    "Clonin' Keys, Makin' Gs": "克隆钥匙，大赚一笔",
    "Souvenir & Swimwear": "纪念品与泳装店",
    "Tenebrae Lux": "暗夜圣光",
    "Aparthotel": "公寓式酒店",
    "Condominiums": "公寓",
    "Condominium": "公寓",
    "Apartments": "公寓",
    "Apartment": "公寓",
    "Towers": "大厦",
    "Tower": "大厦",
    "Offices": "写字楼",
    "Office": "办公室",
    "Hotel & Suites": "酒店及套房",
    "Hotel": "酒店",
    "Suites": "套房",
    "Resort": "度假村",
    "Center": "中心",
    "Centre": "中心",
    "Store": "商店",
    "Shop": "商店",
    "Market": "市场",
    "Mart": "超市",
    "Pawn Shop": "当铺",
    "Gas Station": "加油站",
    "Parking Garage": "停车库",
    "Parking": "停车场",
    "Park": "公园",
    "Beach": "海滩",
    "Bay": "湾",
    "Port": "港",
    "Marina": "码头",
    "Airport": "机场",
    "Clinic": "诊所",
    "Gallery": "画廊",
    "Diner": "小餐馆",
    "Cafe": "咖啡馆",
    "Bistro": "小酒馆",
    "Bar": "酒吧",
    "Club": "俱乐部",
    "Gym": "健身房",
    "Storage": "仓储",
    "Scrapyard": "废车场",
    "Sawmill": "锯木厂",
    "Mine": "矿洞",
    "Shrine": "神龛",
    "Bunker": "地堡",
    "Lighthouse": "灯塔",
    "Mansion": "豪宅",
    "Estate": "庄园",
    "Plaza": "广场",
    "Mall": "商场",
    "Pier": "栈桥",
    "Swell": "斯威尔",
    "North": "北",
    "South": "南",
    "East": "东",
    "West": "西",
    "Northeast": "东北",
    "Northwest": "西北",
    "Southeast": "东南",
    "Southwest": "西南",
}

# 常见路名后缀：放在整词边界替换，避免吞掉其他词
SUFFIX_ZH = [
    ("St Ext", "街延长段"),
    ("Street", "街"),
    ("St", "街"),
    ("Drive", "道"),
    ("Dr", "道"),
    ("Road", "路"),
    ("Rd", "路"),
    ("Avenue", "大道"),
    ("Ave", "大道"),
    ("Way", "道"),
    ("Lane", "巷"),
    ("Ln", "巷"),
    ("Court", "街"),
    ("Ct", "街"),
    ("Place", "街"),
    ("Pl", "广场"),
    ("Circle", "环路"),
    ("Cir", "环路"),
    ("Pkwy", "园道"),
]

ROUTE_DIR = {"SW": "西南", "NW": "西北", "SE": "东南", "NE": "东北"}
ORDINALS = {"1st": "1", "2nd": "2", "3rd": "3", "4th": "4", "5th": "5", "6th": "6", "7th": "7", "8th": "8", "9th": "9",
            "10th": "10", "11th": "11", "12th": "12", "13th": "13", "15th": "15", "16th": "16", "17th": "17", "18th": "18",
            "19th": "19", "20th": "20", "21st": "21", "25th": "25", "26th": "26", "30th": "30", "40th": "40"}


EXTRA_ZH = {
    "Mapped by GTAVIMap, not checked by GTA6Help in the game": "由 GTAVIMap 地图数据标注，尚未经人工实地复核。",
    "Approximate position": "坐标为大致位置，具体场景可能在附近，到点后请环顾周围。",
    "The Gellhorn": "盖尔霍恩酒店",
    "Sumerian": "苏美尔酒店",
    "Neptune Circle": "海王环路",
    "Neptune": "海王环路",
    "E-Z Kwik": "易快便利店",
    "PeeWees": "皮威酒吧",
    "LNB HQ": "雷奥奈达国家银行总部",
    "Nolan Center": "诺兰中心",
    "Nolan": "诺兰中心",
    "Harmony Plaza": "和谐广场",
    "Harmony": "和谐广场",
    "Albany Hotel": "奥尔巴尼酒店",
    "Albany": "奥尔巴尼酒店",
    "Amphitrite Apartment": "安菲特里忒公寓",
    "Amphitrite": "安菲特里忒公寓",
    "Totemica": "图腾尼卡店",
    "Cruda y Asi": "克鲁达亚西餐厅",
    "Mrs B's": "B夫人店",
    "Opulence Condominium": "奥普伦斯公寓",
    "Opulence": "奥普伦斯公寓",
    "Opulens": "奥普伦斯广场",
    "Imperial Plaza": "帝国广场",
    "Imperial": "帝国广场",
    "Lusting Sensations": "欲望感官成人店",
    "The Zaffre": "扎弗雷大厦",
    "Zaffre": "扎弗雷大厦",
    "Marbelle Hotel": "马贝尔酒店",
    "Marbelle": "马贝尔酒店",
    "Avast Apartment": "阿瓦斯特公寓",
    "Avast": "阿瓦斯特公寓",
    "Wheeler Apartments": "惠勒公寓",
    "Wheeler": "惠勒公寓",
    "Bare With Me Gentleman's Club": "坦诚相见绅士俱乐部",
    "Bare With Me Gentleman’s Club": "坦诚相见绅士俱乐部",
    "Bare With Me Gentleman's": "坦诚相见绅士",
    "Bare With Me Gentleman’s": "坦诚相见绅士",
    "Bare With Me": "坦诚相见俱乐部",
    "Sell With A Click": "一键成交房产公司",
    "Welcome": "“欢迎”",
    "Chopper": "定制巡航摩托",
    "Superbikes": "超级摩托赛",
    "Oval": "圆形场地赛",
    "Skid Loop": "滑行环路",
    "Farm Tour": "农场之旅",
    "Blue Shell Oyster Farms": "蓝壳牡蛎养殖场",
    "Naked John": "裸体约翰",
    "Hoochie Mama's": "胡奇老妈餐厅",
    "Parrot Paradise": "鹦鹉天堂",
    "Patty's Oysters": "帕蒂牡蛎店",
    "Oscar's Seafood": "奥斯卡海鲜店",
    "Finn's Diner": "芬恩小餐馆",
    "Cafeteria Sofia": "索菲亚食堂",
    "Caffe Bello": "贝洛咖啡馆",
    "Fuji Kitchen": "富士餐厅",
    "Flaming Grill": "烈焰烤吧",
    "Marbelle": "马贝尔",
    "Aurora Theaters": "极光影院",
    "Cattlerine Residence": "卡特琳住宅",
    "Catterline Residence": "卡特琳住宅",
    "Aruna Apartments": "阿鲁娜公寓",
    "Avast Apartment": "阿瓦斯特公寓",
    "Aichi Condominiums": "爱知公寓",
    "Aruna": "阿鲁娜公寓",
    "Borough Condominiums": "区政公寓",
    "Bright Spring": "春光公寓",
    "Climax Condominiums": "巅峰公寓",
    "Climax": "巅峰公寓",
    "Decor Plaza": "装饰广场",
    "Violet Villas": "紫罗兰别墅",
    "Petra Apartments": "佩特拉公寓",
    "Opulence": "奥普伦斯公寓",
    "Sumerian Hotel": "苏美尔酒店",
    "Dominion Hotel": "多米宁酒店",
    "Atlantis Hotel": "亚特兰蒂斯酒店",
    "Bohemia Hotel": "波希米亚酒店",
    "Marbelle": "马贝尔酒店",
    "Harborside Park": "港滨公园",
    "Bounty Plaza": "赏金广场",
    "Synergy Plaza": "协同广场",
    "Imperial": "帝国广场",
    "Bayside Fashdom": "湾畔时装店",
    "Dream Shoes": "梦幻鞋店",
    "Mart Nouveau": "新艺术商场",
    "Montoya Jewelers": "蒙托亚珠宝店",
    "Montoya": "蒙托亚珠宝店",
    "Alpha Rentals": "阿尔法租赁行",
    "Bugners Getaways": "布格纳度假屋",
    "VCA Motorsports": "VCA 赛车行",
    "Vulcar Marine": "沃尔沃海事服务",
    "Hawthorne Wing": "霍桑配楼",
    "Sterling Tower": "斯特林大厦",
    "Heath Tower": "希斯大厦",
    "Accum Tower": "阿库姆大厦",
    "Marbelle": "马贝尔酒店",
    "Cal": "卡尔",
    "Beelzebub": "别西卜",
    "Dave": "戴夫",
    "Dre'Quan": "德雷奎恩",
    "Chase": "蔡斯",
    "NoFlushers": "拒冲成员",
    "Rockstar": "Rockstar",
    "Welcome to the Hellhole": "欢迎来到地狱坑",
    "Interstate": "州际公路",
    "The Place": "普莱斯大楼",
    "Intermediate Loop": "中环路",
    "Full Loop": "全环路",
    "Basic Loop": "基础环线",
    "Short Loop": "短程环线",
    "Long Loop": "长程环线",
    "Figure 8 Blitz": "8字闪击",
    "Figure 8": "8字形",
    "Goodnight, Dollface, Goodnight": "《晚安，洋娃娃，晚安》",
    "Glenwood Ave": "格伦伍德大道",
    "Glenwood": "格伦伍德",
    "Lotus Two": "莲花二号大厦",
    "Sandy Snacks": "沙滩零食亭",
    "Driftair": "飘航航空",
    "Auto Repair & Collision": "汽车修理与钣金店",
    "Crowex Octaine 'Elite'": "克罗维斯·奥克坦“精英”款",
    "Crowex": "克罗维斯",
    "Octaine": "奥克坦",
    "Ocean Beach Plus": "大洋海滩广场",
    "Black Hole": "黑洞",
    "Black Shots": "黑色射击",
    "Big Shots": "大力神枪店",
    "Sandy": "沙滩",
    "Snack": "零食",
    "PTTYoungin$": "PTT青年帮",
    "Special": "特种弹",
    "Moon": "月轮大厦",
    "Tidemark": "潮痕大厦",
    "LNB": "国家银行",
    "Auto": "汽车",
    "Repair": "修理",
    "Collision": "钣金",
    "Place": "广场",
    "Lotus": "莲花",
    "Shoreline": "海岸线",
    "Hillcrest": "山脊",
    # Weapon English subtitle names (inside parentheses in desc_zh) -> Chinese, so bracket cleaner can strip cleanly
    "Nipper": "尼珀",
    "Kalinga": "卡林加",
    "Raul's": "拉乌尔的",
    "Hunter's": "猎人的",
    "Laird": "莱尔德",
    "Moreland": "莫兰德",
    "Mustang": "野马",
    "Akulus": "阿库鲁斯",
    "Comshot": "爆射管",
    "Gorse": "金雀花",
    "Buntosaurus Bat": "短打龙球棒",
    "Candy Suxxx Bat": "蜜糖·吸宝球棒",
    "Vatra": "瓦特拉",
    "Hobo": "流浪汉",
    "& Associates": "联合帮",
    "Spangled": "闪耀星条",
    "Hunter": "猎人",
    "Declasse": "绝致",
    "Burrito": "虫子面包车",
    "Fra": "FRA",
    "The Red Lotus": "红莲餐厅",
    "海滩 Rose 公寓": "海滩玫瑰公寓",
    "Beach Rose Apartments": "海滩玫瑰公寓",
    "Beach Rose": "海滩玫瑰",
    "Rose": "玫瑰",
    "Russo 总统": "鲁索总统",
    "Russo": "鲁索",
    "Sahara 仓库": "撒哈拉仓库",
    "Sahara": "撒哈拉",
    "Gator 停车库": "鳄鱼停车库",
    "Gator": "鳄鱼",
    "City Picnic 市场": "城市野餐市场",
    "City Picnic": "城市野餐",
    "Mountainside": "山坡赛道",
    "Ranchers": "牧场车手",
    "Street Race": "街头竞速",
    "The Amalfi": "阿马尔菲大厦",
    "Amalfi": "阿马尔菲",
    "on the Water": "水岸",
    "Arcadia": "阿卡迪亚大厦",
    "Kowaachobee": "科瓦乔比",
    "Griffin 自由射击靶场": "格里芬自由射击靶场",
    "Griffin": "格里芬",
    "Shirley": "雪莉",
    "Cadillac": "凯迪拉克",
    "Vamonos Pest": "瓦莫诺斯除虫公司",
    "Vamonos": "瓦莫诺斯",
    "Pest": "除虫",
    "Mitsubishi Eclipse": "三菱日蚀跑车",
    "Mitsubishi": "三菱",
    "Eclipse": "日蚀",
    "Undaunted": "无畏号",
    "UNDAUNTED": "无畏号",
    "Stop! Don't flush": "停下！别冲水",
    "truth": "真相",
    "Memories": "“回忆”",
    "GTA San Andreas": "《侠盗猎车手：圣安地列斯》",
    "Father/Son": "父子情深",
    "WHITE WASH": "洗白",
    "Karen": "凯伦",
    "José Bermúdez": "何塞·贝穆德斯",
    "Jose Bermudez": "何塞·贝穆德斯",
    "L.S. Skinner Propane": "洛圣都斯金纳液化气站",
    "L.S.": "洛圣都",
    "LIAR": "骗子",
    "CHEAT": "出轨",
    "RAT": "老鼠",
    "CHEATER": "骗子",
    "Capri": "卡普里",
    "warehouse": "仓库",
    "Classique Apocalypse Stallion": "经典天启野马跑车",
    "Classique": "经典牌",
    "Apocalypse Stallion": "天启野马跑车",
    "Ahol旅行家": "阿霍尔旅行家",
    "Ahol": "阿霍尔",
    "ghost bike": "幽灵摩托彩绘",
    "What is... out there": "天外有什么",
}


def protect_codes_and_tokens(s):
    slots = {}

    def put(val):
        key = "\x00" + str(len(slots)) + "\x00"
        slots[key] = val
        return key

    s = re.sub(r"https?://\S+", lambda m: put(m.group(0)), s)
    # Protect caliber strings comprehensively BEFORE model codes (.50 Magnum, .45 Cal, 12-Gauge, 7.62x39MM, 40mm Grenade, .22 LR etc.)
    s = re.sub(r"\.?\d+(?:\.\d+)?(?:\s*[x×]\s*\d+(?:\.\d+)?)?\s*(?:-Gauge|Magnum|MM|mm|Cal|LR|BFG|Grenade|Rocket)", lambda m: put(m.group(0)), s)
    s = re.sub(r"\b\d{2}mm\b\s*(?:Grenade|Rocket)?", lambda m: put(m.group(0)), s)
    # protect weapon/vehicle model codes containing letters+digits
    s = re.sub(r"\b[A-Z]{1,6}-?\d+[A-Z]*(?:\s\d+)?\b", lambda m: put(m.group(0)), s)
    # protect "GTA IV" -> "《侠盗猎车手IV》" style handled before; protect standalone GTA version roman
    s = re.sub(r"\bGTA\s+(IV|V|VI|III)\b", lambda m: put("《侠盗猎车手》" if False else f"GTA {m.group(1)}"), s)
    for tok in sorted(KEEP_TOKENS + ["LTD", "DIY", "DJ", "MVP", "FM", "SMG", "SM", "RS", "XL", "XJ", "GT", "TA", "IV", "L2", "R2", "ST", "DX"], key=len, reverse=True):
        s = re.sub(r"(?<![A-Za-z])" + re.escape(tok) + r"(?![A-Za-z])", lambda m: put(m.group(0)), s)
    # Protect ALL-CAPS letter+dash codes like SM-69, FF-SR, KVGA-12 etc
    s = re.sub(r"\b[A-Z]{2,5}-[A-Z0-9]{1,5}\b", lambda m: put(m.group(0)), s)
    return s, slots


def restore_slots(s, slots):
    for key in sorted(slots.keys(), key=len, reverse=True):
        s = s.replace(key, slots[key])
    assert "\x00" not in s, f"unrestored slot in {s[:80]!r}"
    return s


def strip_redundant_paren_en(s):
    # Remove parentheticals like （刺客 Nipper .38） / （Original English Name） when Chinese already precedes it
    def repl(m):
        inner = m.group(1)
        # if inside contains CJK + Latin model duplication like 刺客 Nipper .38 or 莱尔德350 Laird 350 -> drop parenthetical
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", inner))
        has_latin_words = bool(re.search(r"[A-Za-z]{2,}", inner))
        # pure English model/brand code in parens we can keep only if short model e.g.（W-22）? Better drop if Chinese already named outside
        if has_latin_words and len(inner) < 60:
            return ""
        if has_cjk and has_latin_words:
            return ""
        return m.group(0)
    return re.sub(r"（([^（）]{1,60})）", repl, s)


def translate_phrases(s):
    if not s:
        return s
    # Also translate game-posting words in Chinese descriptions
    s = s.replace("“LIAR”“CHEAT”“RAT”", "“骗子”“出轨”“老鼠”").replace("写着“骗子”“出轨”“老鼠”", "写着“骗子”“出轨”“老鼠”")
    s = re.sub(r"\bLevel\s+(\d+)\b", r"\1 层", s)
    # 1) Route names (pure ASCII, before token protection so 'VC' etc don't break phrases)
    def repl_route(m):
        d = ROUTE_DIR[m.group(1)]
        num = ORDINALS.get(m.group(2).lower(), m.group(2).rstrip("th"))
        suf_zh = dict(SUFFIX_ZH).get(m.group(3), m.group(3))
        return f"{d}{num}{suf_zh}"

    s = re.sub(r"\b(SW|NW|SE|NE)\s+(\d+(?:st|nd|rd|th)?)\s*(St Ext|Street|St|Drive|Dr|Road|Rd|Avenue|Ave|Way|Lane|Ln|Court|Ct|Place|Pl|Circle|Cir)\b",
               repl_route, s)
    s = re.sub(r"\b(\d+)(?:st|nd|rd|th)\s+(Street|St|Drive|Dr|Road|Rd|Avenue|Ave)\b",
               lambda m: f"{m.group(1)}" + {"St": "街", "Street": "街", "Ave": "大道", "Avenue": "大道", "Dr": "道", "Drive": "道", "Rd": "路", "Road": "路"}[m.group(2)],
               s)

    # 2) Longest phrase first from combined PHRASE_ZH + EXTRA_ZH (before protecting acronyms like VC / M7)
    merged = dict(PHRASE_ZH)
    merged.update(EXTRA_ZH)
    for ph in sorted(merged.keys(), key=len, reverse=True):
        if ph in s:
            pat = r"(?<![A-Za-z])" + re.escape(ph) + r"(?![A-Za-z])" if re.match(r"^[\x00-\x7F]+$", ph) else re.escape(ph)
            s = re.sub(pat, merged[ph], s)

    # 3) Street suffix replacement for residual 'X St' / 'D St' / 'D St'
    s = re.sub(r"\b([A-Z])\s+(St|Dr|Rd|Ave|Ct|Pl)\b",
               lambda m: f"{m.group(1)}{dict(SUFFIX_ZH).get(m.group(2), m.group(2))}", s)

    # 4) Now protect model codes & allowed acronyms, then run phrase pass again for any adjacent leftovers
    s, slots = protect_codes_and_tokens(s)
    for ph in sorted(merged.keys(), key=len, reverse=True):
        if re.search(r"[A-Za-z]", ph) and ph in s:
            s = s.replace(ph, merged[ph])

    s = restore_slots(s, slots)
    return s


def fill_missing_desc(tasks):
    filled = 0
    for t in tasks:
        if (t.get("desc_zh") or "").strip():
            continue
        g = t["group"]
        nm = t.get("name_zh") or t.get("name_en") or ""
        area = t.get("area_zh") or ""
        base_nm = re.sub(r"（\d+/\d+）$", "", nm).strip()

        if g == "fishing":
            # extract species from 钓鱼点：<species>
            species = nm.split("：", 1)[1] if "：" in nm else nm
            desc = (
                f"这是{species}的垂钓热点区域，位于{area or '标记水域'}一带的水域。"
                f"这类鱼种会在这段水域的特定位置聚集，相对更容易钓到；到了标记位置在岸边或船上抛竿即可。"
            )
        elif g.startswith("card-"):
            desc = (
                f"{base_nm}（收藏卡牌系列「{t.get('tag') or ''}」中的一张卡）。"
                f"这是一处固定的卡牌刷新点，卡牌放在室内桌面、柜台或角落等位置，靠近标记点后按提示拾取即可。"
                f"同一套卡牌收齐后在对应收集系统里计入进度。"
            ).replace("系列「」", "系列")
        elif g == "luxury-watch":
            desc = (
                f"奢侈品手表收藏：{base_nm}。高档腕表常放在住宅、办公室或帮派据点的桌面、柜子、展示台上。"
                f"这一个刷新点对应上面列出的这款手表；找到并在近处拾取即可计入收藏。"
            )
        elif g == "meteorite":
            desc = (
                f"陨石收集点：{base_nm}。这个标记点附近地面上落有一块陨石，外观呈深色岩石状，到点后靠近捡起来即可。"
                f"陨石点位固定，没有时间限制。"
            )
        elif g == "yellow-loot-box":
            desc = (
                f"{base_nm}：这一处标记点固定放有一个黄色战利品箱。到点在箱体所在位置找到并打开即可拿走里面随机掉落的物资。"
            )
        elif g == "kenton-treasure":
            desc = (
                f"肯顿宝藏收藏品：{base_nm}。这是肯顿寻宝任务链中的一件宝物，藏在标记位置指向的具体地点，到点后靠近拾取即可。"
            )
        elif g == "easter-egg":
            desc = (
                f"{base_nm}（{area or '莱昂尼达'}附近的彩蛋地点）。这是从上游游戏地图数据补录的彩蛋点位："
                f"地点本身是固定存在的场景装饰或小事件，走到坐标标记处观察周边细节即可发现。"
            )
        else:
            desc = f"位于{area or '标记位置'}的{nm}。到标记坐标附近查看现场即可。"

        t["desc_zh"] = desc
        filled += 1
    return filled


def clean_zh_text(s):
    # Protect placeholders first while stripping redundant bilingual parentheses: easier do it on raw before translate
    def _strip_paren(m):
        inner = m.group(1)
        # Keep parens that are pure model codes / abbreviations (no lowercase word of 3+ letters)
        if re.search(r"[A-Za-z][a-z]{2,}", inner):
            # If it looks like an English subtitle / duplicate name in parens (and not key glossary), drop it
            if not re.search(r"（?任务", inner):
                return ""
        return m.group(0)
    # strip only parentheses with Latin words before replacement (preserves （1/3）/（标准）/（第3章）)
    s = re.sub(r"（([^（）]{1,70})）", _strip_paren, s)
    s = translate_phrases(s)
    s = re.sub(r"\s{2,}", " ", s)
    s = s.replace("（ ", "（").replace(" ）", "）")
    s = s.replace("。 ", "。").replace("， ", "，")
    s = s.replace("、 ", "、").replace("： ", "：")
    return s


def main():
    tasks_doc = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    guides = json.loads((DATA / "guides_zh.json").read_text(encoding="utf-8"))
    n_filled = fill_missing_desc(tasks_doc["tasks"])

    # Hardcoded remaining specific title fixes from audit
    TITLE_FIX = {
        "Atlantis ruins": "亚特兰蒂斯遗迹",
        "Bay Viewing Scope": "海湾观景望远镜",
        "Dexter’s Garage": "德克斯特的车库",
        "Fireworks Under the Bridge": "桥下烟花",
        "Kenton’s freighter": "肯顿的货轮",
        "Kraken and plane": "克拉肯巨兽与飞机",
        "Kraken and sailboat": "克拉肯巨兽与帆船",
        "Manhunt - Hyde Island": "追捕彩蛋：海德岛",
        "Wishing Well": "许愿井",
        "The Sniper of La Perle 2": "拉佩尔狙击手海报 2",
        "The Sniper of La Perle 3": "拉佩尔狙击手海报 3",
        "The Sniper of La Perle 4": "拉佩尔狙击手海报 4",
    }

    for t in tasks_doc["tasks"]:
        t["name_zh"] = TITLE_FIX.get(t["name_zh"], translate_phrases(t["name_zh"]))
        if t.get("area_zh"):
            t["area_zh"] = translate_phrases(t["area_zh"])
        if t.get("desc_zh"):
            t["desc_zh"] = clean_zh_text(t["desc_zh"])
        if t.get("trig_zh"):
            t["trig_zh"] = clean_zh_text(t["trig_zh"])
        if t.get("note"):
            note = t["note"]
            # Replace stale/contradictory English-only note when entry now has Chinese name/desc
            if "原始资料未提供中文" in note:
                if t.get("desc_zh"):
                    note = "补充自上游游戏文件数据。"
                else:
                    note = "来自上游游戏文件补充点位。"
            t["note"] = clean_zh_text(note)

    # Specific phrase fix for guide text ("Burg" standalone, task name, artist name)
    for slug, g in guides.items():
        for field in ("intro_zh", "how_zh", "tip_zh"):
            if g.get(field):
                txt = g[field]
                txt = txt.replace("Hamlet", "哈姆雷特").replace("Malibu Club", "马里布俱乐部")
                txt = txt.replace("Ahol Sniffs Glue", "阿霍尔（Ahol）")
                txt = txt.replace("“Robbery Opportunity”", "“抢劫机会”").replace('"Robbery Opportunity"', '“抢劫机会”')
                txt = txt.replace("Burg 设施", "伯格设施").replace("五座 Burg", "五座伯格")
                txt = txt.replace("「Clonin' Keys, Makin' Gs」", "「克隆钥匙，大赚一笔」")
                txt = txt.replace("Souvenir & Swimwear", "纪念品与泳装店")
                g[field] = clean_zh_text(txt)

    for t in tasks_doc["tasks"]:
        for f in ("name_zh", "area_zh", "desc_zh", "trig_zh", "note"):
            v = t.get(f) or ""
            assert "ZZQ" not in v and "\x00" not in v, f"placeholder leak in {t['id']} {f}: {v[:80]}"

    (DATA / "tasks.json").write_text(json.dumps(tasks_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA / "guides_zh.json").write_text(json.dumps(guides, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"zh_localize applied: filled_empty_desc={n_filled}")


if __name__ == "__main__":
    main()
