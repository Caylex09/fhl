"""Reproduce the initial import from archived inputs. Use update-roster.py for updates."""
import json
import re
from pathlib import Path

from roster_exports import export_roster

D = Path(__file__).resolve().parent
S = D / 'extraction'
WIKI = 'https://wiki.biligame.com/wcfhl/'
SITE = 'https://dream.163.com/'
ARCHIVE = 'https://www.bilibili.com/video/BV1Ee4y1r7Am/'
VISUAL = 'https://www.bilibili.com/video/BV1sS4y1o7rb/'
HISTORY = 'https://m.3839.com/gamehistorylog/107046.htm'
CDN = 'https://dream.res.netease.com/pc/zt/20220909161108/img/'
TAP = 'https://www.taptap.cn/moment/'
SINA = 'https://www.sina.cn/news/detail/'

def load(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))

aliases = {
    '高长恭':['兰陵王'], '姜太公':['姜子牙','吕尚'], '夫差':['吴王夫差'], '勾践':['越王勾践'],
    '李煜':['南唐后主','南唐后主李煜'], '墨翟':['墨子'], '公输班':['鲁班'], '刘秀':['汉光武帝','汉光武帝刘秀'],
    '元宏':['拓跋宏'], '窦猗房':['窦漪房','窦太后'], '刘病已':['刘询','汉宣帝'], '宣太后':['芈八子'],
    '萧绰':['萧太后'], '庄周':['庄子'], '甄姬':['甄宓'], '潘安':['潘岳'], '李秀宁':['平阳昭公主'],
    '唐伯虎':['唐寅'], '马皇后':['马秀英'], '管道昇':['管道升'],
}
canon = {alias:name for name,names in aliases.items() for alias in names}
canon.update({'鲁班/公输班':'公输班','元宏/拓跋宏':'元宏'})

# Match names already present in public sources to the corresponding directory.
local_names = '''
2001 嬴政 2002 荆轲 2003 高渐离 2004 卫青 2006 上官婉儿 2007 苏轼 2008 佛印 2009 李秀宁
2010 张良 2011 阮籍 2012 嵇康 2013 王昭君 2014 谢玄 2016 武则天 2017 太平公主 2018 李隆基 2019 杨玉环
2020 李白 2021 杜甫 2022 潘安 2023 石崇 2024 绿珠 2025 魏征 2026 巴清 2028 李世民 2029 毛延寿
2030 杨容姬 2031 霍去病 2032 甄姬 2033 曹植 2034 许负 2035 莫邪 2036 柳如是 2037 项羽 2038 虞姬 2039 刘彻
2040 卫子夫 2041 辛弃疾 2042 狄青 2043 宋应星 2044 王羲之 2045 大周后 2046 晏几道 2047 孙思邈 2048 袁天罡 2049 李淳风
2050 崇音 2051 银琰 2052 王贞仪 2053 红拂女 2054 干将 2055 刘邦 2056 韩非 2057 吕雉 2058 曹丕 2059 鱼玄机
2061 花木兰 2062 孙策 2063 梁红玉 2064 西施 2065 小乔 2066 郑和 2067 周瑜 2068 高长恭 2069 李师师
2070 玄奘 2071 赵云 2072 祖冲之 2074 陆游 2075 李清照 2077 范蠡 2078 大乔
2082 谢道韫 2083 李斯 2085 姜太公 2086 屈原 2087 于谦 2088 冯梦龙 2089 唐伯虎
2090 黄道婆 2092 赵匡胤 2099 王阳明 2100 赵孟頫 2101 管道昇 2103 公孙大娘 2107 汤显祖 2109 诸葛亮
2110 陶渊明 2111 刘娥 2112 韩信 2113 欧阳修 2117 蒲松龄 2118 朱元璋 2119 马皇后
2120 王安石 2121 张骞 2122 解忧公主 2123 伍子胥 2124 勾践 2125 夫差 2127 白居易
2131 庄周 2132 白起 2133 李煜 2134 薛涛 2135 狄仁杰 2136 元稹 2137 王实甫 2138 司马迁 2139 司马光
2140 班昭 2141 曹雪芹 2142 孙武 2143 窦猗房 2144 墨翟 2145 公输班 2146 刘秀 2147 阴丽华 2148 戚继光 2149 张居正
2151 李商隐 2152 萧绰 2153 陆羽 2154 李冰 2155 徐霞客 2156 奢香 2159 朱棣 2160 李靖 2161 蒙恬 2162 吴承恩
2163 姬发 2164 邓绥 2165 宋慈 2166 商鞅 2167 元宏 2168 刘禹锡 2170 刘病已 2171 岳飞 2172 张择端
2173 柴荣 2174 苏秦 2175 张仪 2176 宣太后 2177 孙权 2178 谢安
'''.split()
announcements = {
    '王实甫':('468872830038052404','2023-11-02'), '薛涛':('443431391556798996','2023-08-24'),
    '元稹':('456190796861801106',''), '白居易':('463807208098893594','2023-10-19'),
    '蒲松龄':('380117063861011986','2023-03-02'), '马皇后':('387755091978881428','2023-03-23'),
    '朱元璋':('387755091978881428','2023-03-23'), '班昭':('476531652546267768','2023-11-23'),
    '刘秀':('544983890989681166','2024-05-30'), '奢香':('639498848196102225',''),
    '宣太后':('839574678551924479','2026-08-27'), '孙权':('847481962758147355','2026-09-24'),
    '阴丽华':('552614213181246936','2024-06-20'), '窦猗房':('532301689907054056','2024-04-25'),
    '楚庄王':('872437812417268329','2026-11-19'), '柳宗元':('877613725937305648','2026-12-17'),
    '元宏':('743876341379633064','2025-12-11'), '宋慈':('711533694006856757','2025-09-11'),
    '李靖':('661622452878576655','2025-04-17'),
}
official = {
    **{n:(TAP+i,d) for n,(i,d) in announcements.items()},
    '谢安':(SINA+'5356563025103898.html','2026-10-22'), '柴荣':(SINA+'5310865500804654.html','2026-06-18'),
    '岳飞':(SINA+'5290266770805684.html','2026-04-23'),
    '张仪':('https://www.taptap.cn/app/187661/topic?page=4&type=official','2026-07-16'),
    '苏秦':('https://www.taptap.cn/app/187661/topic?page=30','2026-07-23'),
    '徐霞客':('https://www.jiangyin.gov.cn/doc/2025/01/10/1282113.shtml','2025-01-16'),
}
updates = '于谦 姜太公 冯梦龙 陶渊明 刘娥 韩信 欧阳修 王安石 张骞 伍子胥 勾践 夫差 解忧公主 白起 狄仁杰 司马迁 曹雪芹 墨翟 公输班 管道昇 戚继光 萧绰 陆羽 朱棣 张居正 蒙恬 吴承恩 邓绥 姬发 商鞅 刘禹锡 诸葛亮 刘病已'.split()
extra = '刘病已 岳飞 张择端 柴荣 苏秦 张仪 宣太后 孙权 谢安 楚庄王 柳宗元'.split()
art = {
    '公孙大娘':TAP+'318805719312762636', '赵孟頫':TAP+'298114462689265071',
    '庄周':TAP+'514507226199624018', '李商隐':SINA+'5062643805850111.html',
    '司马光':TAP+'473156860963193693', '孙武':SINA+'5052120719427915.html',
    '汤显祖':TAP+'363026686536583481', '王贞仪':'https://shouyou.3dmgame.com/news/60104.html',
    '谢道韫':'https://shouyou.3dmgame.com/news/61098.html', '李冰':'https://bkso.baidu.com/item/%E6%9D%8E%E5%86%B0/67764518',
    '因因':WIKI+'因因', '柳宗元':TAP+'876881483883611450', '元宏':TAP+'744889125076729955',
    '宋慈':TAP+'711523906816574636', '李靖':TAP+'659416686180435933', '窦猗房':TAP+'526090164343146504',
}
portraits = {
    '楚庄王':'chuzhuangwang', '柴荣':'cr', '邓绥':'ds', '姬发':'jifa', '刘病已':'lby',
    '柳宗元':'liuzongyuan', '刘禹锡':'lyx', '宋慈':'songci', '孙权':'sunquan', '苏秦':'suqin',
    '商鞅':'sy', '吴承恩':'wce', '谢安':'xiean', '宣太后':'xuantaihou', '岳飞':'yf',
    '元宏':'yh', '诸葛亮':'zgl', '张仪':'zhangyi', '张择端':'zzr',
}

people = {p['name']:{**p,'origin':'wiki'} for p in load(S/'people-before-update.json')}
people.pop('柳宗元',None)
for p in people.values():
    if p['avatar']:
        p.update(portraitSource=WIKI+'名士图鉴',portraitKind='BWiki 图鉴头像')
for page in load(S/'wiki-person-pages.json')['query']['pages'].values():
    name = page['title']
    rank = re.search(r'^\|稀有度=([天地玄黄])',page['revisions'][0]['*'],re.M)[1]
    people.setdefault(name,dict(name=name,rank=rank,avatar='',isSpirit=rank=='黄',source=WIKI+name,origin='wiki'))

for entry in load(S/'bili-ranks.json')['data']:
    match = re.fullmatch(r'(?:限定联动|天卡降为)?([天地玄])卡\d+[:：]?([^\d]+)',entry['part'])
    if match:
        rank,name = match.groups()
        name = name.split('（')[0]
        name = canon.get(name,name)
        url = f'{ARCHIVE}?p={entry["page"]}'
        p = people.setdefault(name,dict(name=name,rank=rank,avatar='',isSpirit=False,source=url,origin='archive'))
        assert p['rank']==rank,(name,rank)
        p['rankSource'] = url
for name in extra:
    people.setdefault(name,dict(name=name,rank='天',avatar='',isSpirit=False,source=SITE,origin='official'))
for name in updates:
    p = people[name]
    if p['origin'] in ('archive','official'):
        p.update(source=HISTORY,origin='update')
people['张择端'].update(source='https://www.bilibili.com/list/489400034?bvid=BV1Mf5x6fEFT&oid=116555446749412',origin='archive')
for name,(url,date) in official.items():
    people[name].update(source=url,origin='official')
    if date:
        people[name]['releaseDate'] = date
people['因因']['releaseDate'] = '2022-04-03'
for row in load(S/'bili-parts.json')['data']:
    name = re.split(r'\s+CV|\s+：|：CV',row['part'])[0]
    people[canon.get(name,name)]['visualSource'] = f'{VISUAL}?p={row["page"]}'
for name,p in people.items():
    if name in aliases:
        p['aliases'] = aliases[name]
    if name in art:
        p['artworkSource'] = art[name]
    if name in portraits:
        image, = (D/'portraits').glob(f'official-{portraits[name]}_*.png')
        p.update(avatar=f'data/portraits/{image.name}',portraitSource=CDN+image.name.removeprefix('official-'),portraitKind='网易官网展示头像')

inventory = load(S/'local-resource-inventory.json')
codes = dict(zip(local_names[::2],local_names[1::2],strict=True))
for log in inventory.values():
    for dirname in log['character_dirs']:
        if name := codes.get(dirname.split('_')[0]):
            people[name]['resourceDir'] = dirname

ranks, count = export_roster(people.values())
print('名录', ranks, '头像', count)
