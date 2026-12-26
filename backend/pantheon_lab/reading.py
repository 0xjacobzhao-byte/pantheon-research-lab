"""Read financial figures from English and simplified Chinese prose and simple
Markdown source tables.

`read` turns text into facts: a metric, a signed value, a unit and a period. It
never guesses. Wording it does not know is kept beside the figure as `scope`, so
the comparison can refuse to equate "revenue" with "revenue in Asia".
"""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, field
from decimal import Decimal

from .claims import _BULLET, _LOCATOR, _SCALES, _passages

# Metric: kind of value it takes, and the names it goes by. Longer names win.
# "point" metrics describe a moment, so a text's reporting period is not applied.
METRICS = {
    "revenue": (
        "money",
        r"(?:total )?revenues?|net sales|sales|turnover"
        r"|营业总收入|营业收入|总收入|营收|收入",
    ),
    "net revenue": ("money", r"net revenues?|净收入"),
    "cost of sales": ("money", r"cost of (?:sales|revenue|goods sold)|COGS|营业成本"),
    "gross profit": ("money", r"gross profit|毛利润|毛利"),
    "operating income": ("money", r"operating (?:income|profit)|营业利润|经营利润"),
    "operating expenses": ("money", r"operating (?:expenses|costs)|opex|营业费用"),
    "depreciation and amortisation": (
        "money",
        r"depreciation and amorti[sz]ation|D&A"
        r"|折旧(?:及|与|和)?摊销",
    ),
    "EBITDA": ("money", r"EBITDA"),
    "EBIT": ("money", r"EBIT"),
    "net income": (
        "money",
        r"net (?:income|profits?)(?: after tax)?|profit after tax|净利润|纯利",
    ),
    "earnings": ("money", r"earnings"),
    "profit": ("money", r"profits?|利润"),
    "net interest income": ("money", r"net interest income|净利息收入"),
    "credit losses": ("money", r"credit losses|信用减值损失"),
    "operating cash flow": (
        "money",
        r"operating cash flow|cash flow from operations"
        r"|(?:net )?cash (?:flow )?(?:generated )?from operating"
        r" activities|经营(?:活动)?现金流",
    ),
    "capital expenditure": (
        "money",
        r"capital expenditures?|capex|资本(?:性)?(?:支出|开支)",
    ),
    "free cash flow": ("money", r"free cash flow|FCF|自由现金流"),
    "total debt": ("money", r"(?:total|gross) debt|total borrowings|总债务"),
    "net debt": ("money", r"net debt|净债务|净负债"),
    "cash": (
        "money",
        r"cash and (?:cash )?equivalents|cash balance|cash"
        r"|现金及现金等价物",
    ),
    "total assets": ("money", r"total assets|总资产|资产总额"),
    "total liabilities": ("money", r"total liabilities|总负债|负债总额"),
    "total equity": (
        "money",
        r"total equity|净资产",
    ),
    "shareholders' equity": (
        "money",
        r"(?:shareholders|stockholders)['’]? equity|股东权益",
    ),
    "enterprise value": ("money", r"enterprise value|EV|企业价值"),
    "market cap": ("point", r"market cap(?:itali[sz]ation)?|总市值|市值"),
    "fully diluted value": (
        "point",
        r"fully[- ]diluted (?:market cap(?:itali[sz]ation)?"
        r"|valuation|value)|FDV|完全稀释估值",
    ),
    "share price": (
        "point",
        r"(?:share|stock|unit) price|price per share|股价"
        r"|shares (?:closed|trade|traded|are trading|were trading)(?= at)",
    ),
    "dividends": ("money", r"dividends?|distributions?|股息|分红"),
    "token price": ("point", r"token price|price per token|代币价格"),
    "earnings per share": (
        "per share",
        r"earnings per share|EPS"
        r"|每股收益|每股盈利",
    ),
    "dividend per share": (
        "per share",
        r"(?:dividends?|distributions?) per (?:share|unit)"
        r"|DPS|DPU|每股股息|每股派息|每股分红",
    ),
    "book value per share": ("per share", r"book value per share|BVPS|每股净资产"),
    "shares outstanding": (
        "count",
        r"shares (?:outstanding|in issue)|share count"
        r"|outstanding shares|issued shares|总股本",
    ),
    "circulating supply": ("count", r"circulating supply|流通供应量|流通量"),
    "total supply": ("count", r"total supply|总供应量"),
    "maximum supply": ("count", r"max(?:imum)? supply|最大供应量"),
    "gross margin": ("rate", r"gross (?:profit )?margin|毛利率"),
    "operating margin": ("rate", r"operating (?:profit )?margin|营业利润率|经营利润率"),
    "EBITDA margin": ("rate", r"EBITDA margin"),
    "net margin": ("rate", r"net (?:profit |income )?margin|净利率|净利润率"),
    "free cash flow margin": ("rate", r"(?:free cash flow|FCF) margin"),
    "net interest margin": ("rate", r"net interest margin|NIM|净息差"),
    "dividend yield": ("rate", r"dividend yield|distribution yield|股息率"),
    "payout ratio": ("rate", r"(?:dividend )?payout ratio|派息率|派息比率"),
    "return on equity": ("rate", r"return on equity|ROE|净资产收益率"),
    "policy rate": (
        "rate",
        r"policy (?:interest )?rate|benchmark rate|cash rate|政策利率",
    ),
    "inflation": ("rate", r"(?:CPI |consumer price )?inflation|通胀率"),
    "unemployment rate": ("rate", r"unemployment(?: rate)?|失业率"),
    "GDP": ("money", r"GDP|国内生产总值"),
    "price to earnings": (
        "multiple",
        r"(?:trailing )?(?:P/E|PE|price[- ]to[- ]earnings)"
        r"(?: ratio| multiple)?|市盈率",
    ),
    "price to book": (
        "multiple",
        r"(?:P/B|price[- ]to[- ]book)(?: ratio| multiple)?|市净率",
    ),
    "price to sales": (
        "multiple",
        r"(?:P/S|price[- ]to[- ]sales)(?: ratio| multiple)?|市销率",
    ),
    "EV/EBITDA": ("multiple", r"EV/EBITDA(?: ratio| multiple)?"),
    "debt to equity": ("multiple", r"debt[- ]to[- ]equity(?: ratio)?|D/E(?: ratio)?"),
    "net debt to EBITDA": (
        "multiple",
        r"net debt[- ]to[- ]EBITDA(?: ratio)?|net debt/EBITDA",
    ),
    "TVL": ("point", r"TVL|total value locked|总锁仓量"),
}
# A loss is the same metric with the opposite sign.
_LOSSES = {
    "net income": r"net loss(?:es)?|净亏损",
    "operating income": r"operating loss(?:es)?|营业亏损",
    "earnings per share": r"loss per share|每股亏损",
}
_NAMES = sorted(
    [(group, name, 1) for name, (_, group) in METRICS.items()]
    + [(group, name, -1) for name, group in _LOSSES.items()],
    key=lambda item: -len(item[0]),
)

# Longest symbol first. "$", "¥" and "元" do not identify one currency.
_CODES = (
    "USD|SGD|HKD|CNY|CNH|RMB|JPY|EUR|GBP|AUD|CAD|NZD|CHF|TWD|KRW|INR|SEK|NOK|DKK|MYR"
    "|THB|IDR|PHP|VND|PLN|BRL|MXN|ZAR|AED|SAR|TRY|ILS"
)
_PREFIX = {
    "US$": "USD",
    "HK$": "HKD",
    "SG$": "SGD",
    "NT$": "TWD",
    "NZ$": "NZD",
    "AU$": "AUD",
    "CA$": "CAD",
    "S$": "SGD",
    "A$": "AUD",
    "C$": "CAD",
    "$": "$",
    "€": "EUR",
    "£": "GBP",
    "¥": "¥",
    "￥": "¥",
    "₩": "KRW",
    "₹": "INR",
    "人民币": "CNY",
    "人民幣": "CNY",
    "港币": "HKD",
    "港幣": "HKD",
    "RMB": "CNY",
    "CNH": "CNY",
}
_SUFFIX = [
    (r"US dollars?|美元", "USD"), (r"Singapore dollars?|新加坡元|新元|新币", "SGD"),
    (r"Hong Kong dollars?|港元|港币", "HKD"), (r"(?:Japanese )?yen|日元|日圆", "JPY"),
    (r"(?:Chinese )?yuan|renminbi|人民币", "CNY"), (r"euros?|欧元", "EUR"),
    (r"(?:pounds? sterling|pounds?)|英镑", "GBP"), (r"dollars?", "$"), (r"元人民币", "CNY"), (r"元", "元"),
]  # fmt: skip
_CJK_SCALES = {
    "万亿": 12, "千亿": 11, "百亿": 10, "亿": 8, "億": 8, "千万": 7, "百万": 6,
    "万": 4, "萬": 4,
}  # fmt: skip
_POWERS = {**{k: v for k, v in _SCALES.items() if len(k) > 1}, **_CJK_SCALES}
_CJK = r"\u3400-\u9fff"
# English words need a boundary. Chinese runs straight into the next word.
_END = rf"(?:(?<=[{_CJK}])|(?![A-Za-z0-9_]))"
_QUANTITY = re.compile(
    r"(?P<sign>[+\-−–—]\s*|(?:minus|negative) )?"
    rf"(?:(?P<cur>US\$|HK\$|SG\$|NT\$|NZ\$|AU\$|CA\$|S\$|A\$|C\$|[$€£¥￥₩₹]|人民[币幣]|港[币幣]"
    rf"|(?:{_CODES})(?![A-Za-z]))\s*(?P<inner>[+\-−–—]\s*)?)?"
    r"(?P<open>\(\s*)?"
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?![.,]?\d)"
    r"(?P<close>\s*\))?"
    r"(?:\s*(?P<unit>percentage points?|percent|per cent|ppts?|pp|basis points?|bps?"
    r"|times|trillion|billion|million|thousand|tn|bn|mn|mm)(?![A-Za-z0-9])"
    r"|(?P<short>[kmbKMBxX])(?![A-Za-z0-9])"
    r"|\s*(?P<pct>[%％])"
    r"|\s*(?P<cjk>个?百分点|个?基点|倍|万亿|千亿|百亿|亿|億|千万|百万|万|萬))?"
    r"(?P<cents>\s*(?:(?:Singapore|Hong Kong|US)\s+)?cents?(?![A-Za-z]))?"
    r"(?:\s*(?P<after>" + "|".join(p for p, _ in _SUFFIX) + rf"|{_CODES})(?![A-Za-z]))?"
    r"(?P<count>\s*(?:shares|tokens|coins|units|股|枚))?",
    re.IGNORECASE,
)

_MONTHS = {
    m: i
    for i, m in enumerate(
        "jan feb mar apr may jun jul aug sep oct nov dec".split(), start=1
    )
}
_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
    r"|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_DATE = (
    rf"(?:\d{{1,2}} {_MONTH},? 20\d\d|{_MONTH} \d{{1,2}},? 20\d\d|{_MONTH} 20\d\d"
    rf"|\d{{1,2}} {_MONTH}(?!\w))"
)
_FY = r"(?:FY\s?|fiscal(?: year)? |financial year )"
_YEAR = r"(?:20\d\d(?:/\d\d)?|\d\d(?!\d))"
_ORDINAL = {"first": 1, "second": 2, "third": 3, "fourth": 4, "一": 1, "二": 2,
            "三": 3, "四": 4}  # fmt: skip
_CN_YEAR = r"(?P<{0}y>20\d\d)\s*(?P<{0}f>财年|财政年度|年度?)"
_PERIOD = re.compile(
    rf"(?:the )?(?P<span>year|twelve months|quarter|three months|six months|half[- ]year"
    rf"|nine months)(?:[- ]end(?:ed|ing)(?: on)?| to| through) (?P<spandate>{_DATE})"
    rf"|(?:(?P<ttm>TTM|LTM|(?:trailing|last) (?:twelve|12)[- ]months?|过去十二个月))"
    rf"(?:(?: to| ended| at)? (?P<ttmdate>{_DATE}|Q[1-4] 20\d\d))?"
    rf"|(?:(?P<q>Q[1-4]|[1-4]Q)|(?:the )?(?P<qw>first|second|third|fourth)[- ]quarter)"
    rf"(?:(?: of)?\s*(?P<qf>{_FY})?(?P<qy>{_YEAR}))?"
    rf"|(?:(?P<h>H[12]|[12]H)|(?:the )?(?P<hw>first|second)[- ]half)"
    rf"(?:(?: of)?\s*(?P<hf>{_FY})?(?P<hy>{_YEAR}))"
    rf"|(?:9M|(?:the )?(?:first )?nine months)(?: of)?\s*(?P<nf>{_FY})?(?P<ny>{_YEAR})"
    rf"|(?:YTD|year[- ]to[- ]date) (?P<ytd>20\d\d)"
    rf"|{_FY}(?P<fy>{_YEAR})"
    r"|(?:at |by )?(?:the )?(?:end of|year[- ]end) (?P<end>20\d\d)|(?P<cnend>20\d\d)年(?:末|底)"
    rf"|(?:as (?:of|at) |at )?(?P<date>{_DATE})"
    r"|(?:截至|截止)?(?P<dy>20\d\d)年(?P<dm>\d{1,2})月(?:(?P<dd>\d{1,2})日(?P<dspan>止(?:的)?(?:财政)?年度?)?)?"
    rf"|(?:{_CN_YEAR.format('cq')})?第?(?P<cq>[一二三四1-4])季度"
    rf"|{_CN_YEAR.format('ch')}?(?P<ch>上|下)半年"
    rf"|(?:{_CN_YEAR.format('cn')})?(?P<nine>前(?:九个月|三季度))"
    rf"|{_CN_YEAR.format('c')}(?!\d{{1,2}}月)"
    r"|(?:full[- ]year |calendar(?: year)? |CY)?(?P<plain>(?:19|20)\d\d)(?![,.]?\d|\s?[%％])",
    re.IGNORECASE,
)

_UP = (r"grew|grown|growing|raised|lifted|boosted|more(?= than (?:a year|last year|the (?:previous|prior)))|rose|risen|rising|increased|increasing|up|higher|climbed"
       r"|gained|expanded|widened|jumped|surged|improved|advanced"
       r"|增长|上升|上涨|增加|提高|提升|扩大|上调")  # fmt: skip
_DOWN = (r"cut|lowered|trimmed|less(?= than (?:a year|last year|the (?:previous|prior)))|fell|fallen|falling|declined|declining|decreased|down|lower|dropped|slipped"
         r"|contracted|narrowed|shrank|slid|slowed|eased|reduced"
         r"|下降|下滑|减少|下跌|降低|收窄|下调")  # fmt: skip
_TOKENS = [
    ("basis", r"(?:from|on|over|versus|vs\.?|compared (?:with|to)|than) (?:(?:a|the|one) )?"
              r"(?:year (?:earlier|ago|before)|(?:previous|prior|preceding)[- ]year"
              r"(?: period)?|last year)"
              r"|year[- ](?:on|over)[- ]year|yoy|y/y|(?:较|比)?(?:上年|去年)同期(?=\s*[增上下减])"
              r"|较上年|比上年|较去年|比去年|同比", "yoy"),
    ("basis", r"quarter[- ](?:on|over)[- ]quarter|qoq|q/q|sequentially"
              r"|(?:from|on|over) the (?:previous|prior|preceding) quarter|环比", "qoq"),
    ("basis", r"month[- ](?:on|over)[- ]month|mom|m/m", "mom"),
    ("ago", r"(?:in )?(?:a year (?:earlier|ago|before)|the (?:year before|(?:previous"
            r"|prior) year)|上年同期|去年同期|上年|去年)", None),
    ("noun", r"growth|increase|rise|expansion|增长率|增速|增幅|涨幅", 1),
    ("noun", r"decline|decrease|drop|fall|reduction|contraction|降幅|跌幅", -1),
    ("dir", _UP, 1),
    ("dir", _DOWN, -1),
    ("cause", r"(?:mainly |primarily |largely |partly )?(?:driven by|due to|because(?: of)?"
              r"|thanks to|helped by|supported by|reflecting|on the back of|as a result of)"
              r"|主要由于|由于|得益于|受益于", None),
    ("bound", r"(?:more|less|greater|fewer|higher|lower) than"
              r"(?= (?:[A-Z]{0,3}[$€£¥]|[A-Z]{3} ?\d|\d))|up to|at (?:least|most)|over"
              r"|under|above|below|exceed(?:s|ed|ing)?|nearly|almost|超过|不足|至少|至多"
              r"|不到|接近|近|逾", None),
    ("vs", r"(?:as )?compared (?:with|to)|versus|vs\.?|against|than|相比|较|比", None),
    ("from", r"from|从|由", None),
    ("to", r"to|至|到", None),
    ("by", r"by", None),
    ("cop", r"closed(?= at)|was|were|is|are|of|at|stood|reached|came in|totall?ed|amounted|hit"
            r"|为|是|达到?|录得|实现", None),
    ("approx", r"about|approximately|around|roughly|circa|约|大约|左右", None),
    ("sep", r"and|while|but|whereas|so|thus|hence|therefore|因此|所以|和|及|与|而|并且?|同时", None),
    ("light", r"the|an?|its|our|their|it|we|which|that|with|for|in|on|during|has|had"
              r"|have|been|also|company(?:['’]s)?|group(?:['’]s)?|reported|recorded"
              r"|posted|delivered|generated|produced|achieved|earned|spent|made|paid|declared|booked"
              r"|stands|showed|shows|there|this|said|says|announced|disclosed|told|carried"
              r"|came|comes|come|taking|bringing|leaving|ending|own|as|ended(?= (?:the|its) )|显示|公布|披露|其中|了|的|在|于|公司|本公司|集团|其"
              r"|期内|亦", None),
    ("word", r"(?:made|makes|making) up", None),
    ("soft", r"strong(?:ly)?|sharp(?:ly)?|significant(?:ly)?|solid(?:ly)?|robust(?:ly)?"
             r"|modest(?:ly)?|slight(?:ly)?|healthy|impressive|大幅|显著|稳健|小幅", None),
]  # fmt: skip
_TOKENS = [
    (kind, re.compile(rf"(?:{pattern}){_END}", re.IGNORECASE), data)
    for kind, pattern, data in _TOKENS
]
_METRIC_RE = [
    (re.compile(rf"(?:{alias}){_END}", re.IGNORECASE), name, sign)
    for alias, name, sign in _NAMES
]
# "It had been SGD 3.0 billion" continues the sentence before it.
_PRONOUN = re.compile(
    r"\s*(?:(?i:in|for) [^,.]{2,20}?,? )?(?:[Ii]t|This|That)(?: figure)? (?:was|is|had been|compares? (?:with|to)|compared"
    r" (?:with|to)|rose|fell|grew)\b"
)
# Names of issuers. A capitalized word alone could be a segment, so the text must
# also use it as a company: "Aster Works' revenue", "Aster Works reported".
_CAP = r"(?<!\w)[A-Z][\w&.-]{0,30}\w(?!\w)"
_NAME = rf"{_CAP}(?: (?:& |of |and )?{_CAP}){{0,4}}"
_SAYS = (
    r"(?:,? (?:has |have |had |today |also )?(?:had|made|increased|grew|lifted|cut|reported|announced|declared|said|posted|recorded"
    r"|published|generated|paid|raised|issued|earned|shares|expects|plans|delivered"
    r"|completed|sold|bought|spent|trades|ended|closed)(?!\w))"
)
_OWNS = r"(?:['’]s|(?<=s)['’])(?= )"
_LEGAL = (
    r"(?:Inc|Ltd|Limited|plc|PLC|Corp|Corporation|Holdings|Group|Bank|Berhad|AG|SA|NV"
    r"|Trust|REIT)"
)
# The company must be the subject of the opening sentence. One capitalized word
# there proves nothing ("Gaming posted revenue of..."), so it needs a legal form.
_ISSUER = re.compile(
    rf"[\s#*]*(?:(?:In|For|During) (?:[^,.\n]{{2,30}}, |(?:FY ?)?20\d\d ))?(?:The )?"
    rf"(?:(?P<legal>{_NAME} {_LEGAL})(?!\w)\.?"
    rf"|(?P<name>{_CAP}(?: (?:& |of |and )?{_CAP}){{1,4}})(?={_OWNS}|{_SAYS}|,? (?:20\d\d|FY))"
    rf"|(?P<cn>[{_CJK}]{{2,10}}?(?:公司|集团|银行|股份|控股))"
    rf"|(?P<trade>[{_CJK}]{{2,10}}?(?:制药|科技|能源|电子|汽车|食品|物流|地产|保险|证券)))"
)
_NOT_ISSUER = re.compile(
    r"\b(?:Asia|Asian|Pacific|Europe|European|America|Americas|American|Africa|EMEA|APAC"
    r"|China|Chinese|Japan|India|Singapore|Hong|Kong|Korea|Germany|France|Australia"
    r"|North|South|East|West|Northern|Southern|Eastern|Western|Middle|Central|Latin"
    r"|Greater|Global|International|Domestic|Overseas|Other|Rest|Region|Retail"
    r"|Wholesale|Consumer|Commercial|Corporate|Institutional|Private|Wealth|Asset"
    r"|Management|Banking|Insurance|Cloud|Services|Software Services|Devices|Products"
    r"|Hardware|Advertising|Segment|Division|Business|Unit|Upstream|Downstream|Online"
    r"|Country|Government|Ministry|Office|Bureau|Treasury|Reserve|Investment|Gaming"
    r"|Mobility|Automotive|Healthcare|Media|Payments|Lending|Organic|Associates?"
    r"|Subsidiar(?:y|ies)|Rival|Competitor|Customer|Supplier)\b"
    r"|业务|分部|地区|海外|国内|亚洲|部门|板块|联营|合营|附属|子公司|母公司"
)
# Words that say some name in the text is only part of a company.
_PART = re.compile(
    r"\b(?:segments?|divisions?|subsidiar(?:y|ies)|business (?:units?|lines?)"
    r"|(?:unit|arm|brand|part) of|parent|owner|owned by|holding company)\b"
    r"|母公司|子公司|控股股东|分部",
    re.IGNORECASE,
)
# Sentence openers that are capitalized but belong to no name.
_PLAIN = re.compile(
    r"(?:It|Its|This|That|These|They|We|He|She|You|Our|Their|Both|While|Although|But|And"
    r"|Management|Shares|Shareholders|Directors|Analysts|Investors|Revenue|Sales|Profit"
    r"|Total|Net|Gross|Operating|During|After|Before|Since|When|If|As|With|Under|Even"
    r"|Over|At|On|By|From|A|An)\b"
)
_WORD = re.compile(rf"[^\W\d_{_CJK}]+(?:['’\-][^\W\d_{_CJK}]+)*|[{_CJK}]|\w+|\S")
_ATTRIBUTION = re.compile(
    r"(?:filing|report|source|release|statement|document|excerpt|annual"
    r"|says?|states?|stated|notes?|noted|according|writes|per|quote[sd]?)$",
    re.IGNORECASE,
)
_QUOTED = re.compile(r"“([^“”]+)”|\"([^\"\n]+)\"|「([^「」]+)」|『([^『』]+)』")
# Longer runs without a sentence end are tables or noise. They stay unread.
LONGEST = 2_000
# "Whole year" adds nothing once the figure is known to cover a year.
_WHOLE = {"full", "whole", "entire", "full-year", "annual", "year", "全年"}
# Wording that changes what the figure before it covers.
_QUALIFIES = re.compile(
    r"including|excluding|of which|before|after|net of|adjusted|subject to|provided"
    r"|assuming|unless|if|包括|不包括|剔除|扣除",
    re.IGNORECASE,
)
# "SGD 5 million or more" gives a limit.
_BOUNDED = re.compile(r"\s*(?:or (?:more|less|higher|lower)\b|以上|以下|以内)", re.I)
_PACE = re.compile(
    r"\s*(?:(?:a|per|each|every) year\b|p\.a\.|annually|annuali[sz]ed|CAGR|compound)"
    r"|(?:的)?(?:年均|复合)",
    re.IGNORECASE,
)
_LESS_IS_BETTER = {
    "cost of sales", "operating expenses", "capital expenditure", "credit losses",
    "total debt", "net debt", "total liabilities", "unemployment rate", "inflation",
    "payout ratio", "debt to equity", "net debt to EBITDA",
}  # fmt: skip
_BALANCES = {
    "total debt", "net debt", "cash", "total assets", "total liabilities",
    "total equity", "shareholders' equity",
}  # fmt: skip
# Words in a heading that say nothing about what a figure covers.
_GENERIC = re.compile(
    r"(?:results?|final|highlights?|summary|key|figures?|financial|financials|overview|report"
    r"|annual|quarterly|interim|performance|metrics?|statements?|data|below|following"
    r"|update|full|year|main|points?|details?|income|balance|sheet|earnings|release"
    r"|excerpt|source|业绩|摘要|财务|报告|数据|年度|概要|要点|主要|经营|情况|如下|以下)+$",
    re.IGNORECASE,
)
# A sentence without figures can still change what its neighbours mean.
_FRAME = re.compile(
    r"\b(?:targets?|forecasts?|guidance|expect(?:s|ed|ations?)?|outlook|pro forma"
    r"|illustrative|hypothetical|scenario|budget|estimates?|assum\w+|segment|division"
    r"|arm|(?:joint )?ventures?|brand|plant|fund|branch|critics|analysts"
    r"|business|unit|region|subsidiary|associate|rival|competitor|customer|supplier"
    r"|Asia|Europe|America|Africa|China|Japan|India|overseas|domestic|international"
    r"|if)\b|目标|预测|预计|指引|假设|分部|业务|子公司|联营|海外|国内|地区|竞争对手",
    re.IGNORECASE,
)
_CAVEAT = re.compile(
    r"\s*(?:It|This|That|These|They|The (?:figures?|amounts?|dividends?|numbers?|total))\b"
    r".*\b(?:subject to|exclud\w+|includ\w+|assum\w+|unaudited|provisional|preliminary"
    r"|estimate[sd]?|pro forma|adjusted|before|after|target|forecast|not)\b"
    r"|.*\b(?:exclud(?:e|es|ing)|unaudited|provisional|preliminary|pro forma)\b"
    r"|\s*(?:该|上述|以上|这).*(?:尚需|未经|包括|不含|剔除|初步|预计|未)",
    re.IGNORECASE | re.DOTALL,
)
# "Results for the year ended 31 December 2025" dates the figures after it.
_RESULTS = re.compile(r"\b(?:results|highlights|earnings)\b|业绩|年报", re.IGNORECASE)
# A plan names a year that no result belongs to.
_FORWARD = re.compile(
    r"\b(?:will|expect(?:s|ed|ations?)?|plans?|planned|forecasts?|targets?|guidance"
    r"|outlook|budget(?:s|ed)?|aims?|intends?|projects?|projected|anticipates?|may"
    r"|could|should|would|next)\b|预计|计划|目标|预测|指引|展望|预期|有望|拟|将",
    re.IGNORECASE,
)
_ORIGIN = re.compile(
    r"\b(?:founded|established|incorporated|listed|since)\b|成立|创立|上市", re.I
)
_WHOLE_GROUP = re.compile(
    r"\b(?:group|company|consolidated|total)\b|集团|公司|合并", re.IGNORECASE
)
_GROUP = re.compile(r"\b(?:group|consolidated)\b|集团|合并", re.IGNORECASE)
_PER_SHARE = re.compile(r"\s*(?:per|a) (?:share|unit)\b", re.IGNORECASE)
_UNIT_WORDS = {"per", "a", "share", "unit"}
_EACH = {
    "dividends": "dividend per share",
    "earnings": "earnings per share",
    "net income": "earnings per share",
    "profit": "earnings per share",
}
MASK = "\ue000"
EARLIER = "The earlier period is not named."


@dataclass
class Fact:
    text: str
    span: tuple[int, int]
    passage: tuple[int, int]
    metric: str
    role: str  # "level" or "change"
    value: Decimal
    step: Decimal  # one unit in the last written place
    unit: str
    currency: str = ""
    period: str = ""
    period_from: str = ""  # "stated", "implied", "only", "heading" or "column"
    basis: str = ""
    trend: int = 0
    prior: bool = False
    approx: bool = False
    scope: tuple[str, ...] = ()
    after: list = field(default_factory=list)  # (words, span, is_cause)
    base: Fact | None = None
    loss: bool = False  # a change in the size of a loss
    context: str = ""  # the text this fact came from, for currency hints
    label: str = ""  # wording used when no known metric is named
    problem: str = ""
    frame: list = field(default_factory=list)  # spans of sentences that limit it

    def reversed_loss(self, metric):
        """A direction word next to a loss describes the size of the loss."""
        return bool(metric) and metric[0] == self.metric and metric[1] < 0


@dataclass
class Token:
    kind: str
    start: int
    end: int
    text: str
    data: object = None


@dataclass
class Reading:
    facts: list
    unread: list  # (span, reason)
    quotes: list  # (inner span)
    references: list
    passages: list


def _date(text):
    month = _MONTHS[re.search(_MONTH, text, re.IGNORECASE).group()[:3].lower()]
    year = re.search(r"20\d\d", text)
    day = re.search(r"(?<!\d)\d{1,2}(?!\d)", text)
    if day and not 1 <= int(day.group()) <= monthrange(2024, month)[1]:
        return "impossible date"
    if not year:
        name = next(k for k, v in _MONTHS.items() if v == month).title()
        return f"{int(day.group())} {name}"
    return f"{year.group()}-{month:02d}" + (f"-{int(day.group()):02d}" if day else "")


def _year(text):
    return text[:4] if len(text) >= 4 else "20" + text


def _period(m):
    g = m.groupdict()
    if g["span"]:
        size = {"y": "12M", "t": "12M", "q": "3M", "s": "6M", "h": "6M", "n": "9M"}
        word = g["span"].lower()
        size = "3M" if word.startswith("three") else size[word[0]]
        full = _date(g["spandate"])
        if "impossible" in full:
            return full
        if full[8:] and int(full[8:]) <= 20:
            return f"{size} to {full}"  # Not a month end.
        end = full[:7]
        # Twelve months to December are the calendar year, and so on.
        year, month = end[:-3], end[-2:]
        same = {
            ("12M", "12"): "", ("9M", "09"): "9M ", ("6M", "06"): "H1 ",
            ("6M", "12"): "H2 ", ("3M", "03"): "Q1 ", ("3M", "06"): "Q2 ",
            ("3M", "09"): "Q3 ", ("3M", "12"): "Q4 ",
        }.get((size, month))  # fmt: skip
        if same is not None and year.isdigit():
            return f"{same}{year}"
        return f"{size} to {end}"
    if g["ttm"]:
        end = g["ttmdate"]
        if not end:
            return "TTM"
        return "TTM to " + (end.upper() if end[0] in "Qq" else _date(end)[:7])
    if g["q"] or g["qw"]:
        n = _ORDINAL[g["qw"].lower()] if g["qw"] else re.search(r"\d", g["q"]).group()
        year = f" {'FY' if g['qf'] else ''}{_year(g['qy'])}" if g["qy"] else ""
        return f"Q{n}{year}"
    if g["h"] or g["hw"]:
        n = _ORDINAL[g["hw"].lower()] if g["hw"] else re.search(r"\d", g["h"]).group()
        return f"H{n} {'FY' if g['hf'] else ''}{_year(g['hy'])}"
    if g["ny"]:
        return f"9M {'FY' if g['nf'] else ''}{_year(g['ny'])}"
    if g["ytd"]:
        return f"YTD {g['ytd']}"
    if g["fy"]:
        year = g["fy"]
        return "FY" + (year if "/" in year else _year(year))
    if g["end"] or g["cnend"]:
        return f"{g['end'] or g['cnend']}-12-31"
    if g["date"]:
        return _date(g["date"])
    if g["dy"]:
        month, day = int(g["dm"]), int(g["dd"] or 1)
        if not (1 <= month <= 12 and 1 <= day <= monthrange(2024, month)[1]):
            return "impossible date"
        if g["dspan"]:
            return g["dy"] if month == 12 else f"12M to {g['dy']}-{month:02d}"
        return f"{g['dy']}-{month:02d}" + (f"-{day:02d}" if g["dd"] else "")

    def cn(key):
        fiscal = "FY" if (g[key + "f"] or "").startswith("财") else ""
        return f"{fiscal}{g[key + 'y']}"

    if g["cq"]:
        n = _ORDINAL.get(g["cq"], g["cq"])
        return f"Q{n} {cn('cq')}" if g["cqy"] else f"Q{n}"
    if g["ch"]:
        return f"H{1 if g['ch'] == '上' else 2} {cn('ch')}"
    if g["nine"]:
        return f"9M {cn('cn')}" if g["cny"] else "9M"
    return cn("c") if g["cy"] else g["plain"]


def period_shape(period):
    """Length and family of a period, ignoring which one it is."""
    if not period:
        return "", ""
    if period.startswith(("FY", "12M", "TTM")) or re.fullmatch(r"\d{4}", period):
        family = re.match(r"FY|12M|TTM|", period).group() or "CY"
        return "year", family
    if period.startswith(("Q", "3M")):
        return "quarter", "3M" if period[0] == "3" else "FY" if "FY" in period else "Q"
    if period.startswith(("H", "6M")):
        return "half", "6M" if period[0] == "6" else "FY" if "FY" in period else "H"
    if period.startswith(("9M", "YTD")):
        return "partial", re.sub(r"\d{4}.*", "", period)
    return "date", str(len(period))


def earlier(period, basis="yoy"):
    """The comparison period, or "" when the text does not settle it."""
    if basis == "qoq":
        m = re.fullmatch(r"Q([1-4])( (?:FY)?)(\d{4})", period)
        if not m:
            return ""
        n, year = int(m[1]) - 1, int(m[3])
        return f"Q{n or 4}{m[2]}{year if n else year - 1}"
    if basis != "yoy" or "/" in period:
        return ""
    return re.sub(r"\d{4}", lambda y: str(int(y.group()) - 1), period, count=1)


def _quantity(m):
    """Return (value, step, unit, currency, problem) for one written number."""
    g = m.groupdict()
    digits = g["num"].replace(",", "")
    unit = (g["unit"] or g["short"] or g["cjk"] or g["pct"] or "").lower()
    problem = ""
    marks = [s.strip() for s in (g["sign"], g["inner"]) if s and s.strip()]
    loose = g["sign"] and g["sign"][0] in "-−" and g["sign"][1:]
    if any(mark in "–—" for mark in marks) or loose:
        problem = "A dash here may be a minus sign or punctuation."
    if len(digits) > 24:
        problem = "This number is too long to compare."
        digits = digits[:24]
    if len(marks) > 1 or (marks and g["open"]):
        problem = "The sign is written twice."
    negative = any(mark != "+" for mark in marks) or bool(g["open"])
    power, kind = 0, "number"
    if unit in {"%", "％", "percent", "per cent"}:
        kind = "percent"
    elif unit.startswith(("percentage", "pp")) or unit.endswith("百分点"):
        kind = "points"
    elif unit.startswith(("basis", "bp")) or unit.endswith("基点"):
        kind, power = "points", -2
    elif unit in {"x", "times", "倍"}:
        kind = "multiple"
    elif unit:
        power = _POWERS.get(unit, _SCALES.get(unit, 0))
        kind = "amount"
    code = g["cur"] or ""
    currency = _PREFIX.get(code.upper(), code.upper())
    if g["after"]:
        name = g["after"].strip()
        tail = next(
            (c for p, c in _SUFFIX if re.fullmatch(p, name, re.IGNORECASE)),
            _PREFIX.get(name.upper(), name.upper()),
        )
        # "人民币34亿元" writes one currency twice.
        if currency and tail not in (currency, "元", "$"):
            problem = "Two currencies are written on one figure."
        currency = currency or tail
    if g["cents"]:
        power -= 2
        word = g["cents"].split()[0].lower()
        named = {"singapore": "SGD", "hong": "HKD", "us": "USD"}.get(word, "")
        currency = currency or named or "cents"
    if currency:
        if kind in {"percent", "points", "multiple"}:
            problem = "A currency and a rate are written on one figure."
        kind = "money"
    elif g["count"]:
        kind = "count"
    exponent = -len(digits.partition(".")[2]) + power
    value = Decimal(digits).scaleb(power)
    return (
        (-value if negative else value),
        Decimal(1).scaleb(exponent),
        kind,
        currency,
        problem,
    )


def _footnote(text, start, at, out):
    """A lone star after a figure points to a note. Paired stars are emphasis."""
    return (
        bool(out)
        and out[-1].kind == "figure"
        and text[at + 1 : at + 2] != "*"
        and text.count("*", start, at) % 2 == 0
    )


def _bare(m):
    return not any(
        m[k] for k in ("cur", "unit", "short", "cjk", "pct", "after", "count")
    )


def _tokens(text, start, end, subject):
    out, at = [], start
    while at < end:
        ch = text[at]
        if ch.isspace():
            at += 1
            continue
        if ch == MASK:
            stop = at
            while stop < end and text[stop] == MASK:
                stop += 1
            out.append(Token("quote", at, stop, ""))
            at = stop
            continue
        found = None
        if subject and (m := subject.match(text, at, end)):
            found = Token("light", at, m.end(), m.group(), "subject")
        if not found and (m := _PERIOD.match(text, at, end)) and m.end() > at:
            tail = text[m.end() : m.end() + 1]
            unit = re.match(
                r"\s*(?:million|billion|trillion|thousand|bn|mn|tn|万|亿|元|x\b|shares)",
                text[m.end() : end],
                re.IGNORECASE,
            )
            if not (tail.isascii() and tail.isalnum()) and not (
                unit and m["plain"] and m.group().isdigit()
            ):
                found = Token("period", at, m.end(), m.group(), _period(m))
        if not found and ch == "(":
            # Accounting brackets hold a whole amount, after "was" or ":".
            m = re.compile(r"\(\s*").match(text, at)
            q = _QUANTITY.match(text, m.end(), end)
            shut = q and re.compile(r"\s*\)(?!\w)").match(text, q.end())
            if shut and not q["open"]:
                last = next((t for t in reversed(out) if t.kind != "light"), None)
                linked = last and (last.kind in {"cop", "metric"} or last.text in ":=")
                if linked:
                    found = Token("figure", at, shut.end(), text[at : shut.end()], q)
                    found.kind = "bracketed" if last.kind != "metric" else "unclear"
        if not found and (m := _QUANTITY.match(text, at, end)):
            tail = text[m.end() : m.end() + 1]
            before = text[at - 1 : at] if at > start else ""
            glued = tail and (tail.isascii() and tail.isalnum() or tail in "_/°‰†‡")
            if m["open"] and not m["close"]:
                pass  # "(2024: USD 5 million)" opens an aside, not a negative.
            elif not glued and not (m["close"] and not m["open"]):
                found = Token("figure", at, m.end(), m.group().rstrip(), m)
            elif m["close"] and not m["open"] and not glued:
                # "(12.3%)" closes outside the number.
                stop = m.end("num")
                found = Token("figure", at, stop, text[at:stop], None)
                again = _QUANTITY.match(text, at, stop)
                found.data = again
            if found and before and (before.isalnum() and before.isascii()):
                found = None
        if not found:
            for pattern, name, sign in _METRIC_RE:
                if m := pattern.match(text, at, end):
                    if not found or m.end() > found.end:
                        found = Token("metric", at, m.end(), m.group(), (name, sign))
        if not found or found.kind == "metric":
            for kind, pattern, data in _TOKENS:
                m = pattern.match(text, at, end)
                if m and (not found or m.end() > found.end):
                    found = Token(kind, at, m.end(), m.group(), data)
        if not found:
            if ch in ",;，；、()（）[]" or (ch in "–—" and text[at - 1 : at].isspace()):
                found = Token("sep", at, at + 1, ch)
            elif ch in ":=：":
                found = Token("cop", at, at + 1, ch)
            elif ch == "*" and _footnote(text, start, at, out):
                found = Token("word", at, at + 1, ch)
            elif ch in ".!。！'\"“”‘’*_`•#「」『』":
                found = Token("light", at, at + 1, ch)
            elif ch == "~":
                found = Token("approx", at, at + 1, ch)
            else:
                m = _WORD.match(text, at, end)
                found = Token("word", at, m.end(), m.group())
        out.append(found)
        at = found.end
    return _relabel(out)


_FIGURES = {"figure", "bracketed", "unclear"}


def _relabel(tokens):
    """Give a word its grammar only where the grammar holds. The rest is wording.

    "Down payments" is not a decrease and "loans to banks" gives no end point.
    """
    for i, t in enumerate(tokens):
        rest = tokens[i + 1 :]
        after = rest[0] if rest else None
        solid = next((n for n in rest if n.kind not in {"light", "approx"}), None)
        word = t.text.lower()
        if t.kind == "period" and "impossible" in t.data:
            t.kind = "word"
        elif (
            word in {"on", "over"}
            and after
            and after.kind == "period"
            and period_shape(after.data)[0] != "date"
        ):
            t.kind = "vs"  # "up 5% on 2024"
        elif (
            word == "to"
            and i
            and tokens[i - 1].text.lower()
            in {"is", "are", "was", "were", "has", "have", "had"}
        ):
            t.kind = "word"  # "Revenue is to reach" is a plan, not a result.
        elif t.kind == "bound" and not (solid and solid.kind in _FIGURES):
            t.kind = "word"
        elif t.kind in {"to", "from"} and (
            not solid
            or solid.kind not in _FIGURES | {"period", "metric", "cop", "bound", "ago"}
            or after.data == "subject"
        ):
            t.kind = "word"
        elif t.kind in {"dir", "noun"} and after:
            target = tokens[i + 2].text.lower() if i + 2 < len(tokens) else ""
            if (
                after.kind == "word"
                or (t.kind == "noun" and after.kind == "metric")
                or (t.kind == "dir" and after.kind == "metric" and target == "of")
            ):
                t.kind = "word"
        elif (
            word in {"paid", "earned", "made", "declared", "booked", "own"}
            and i
            and tokens[i - 1].kind in {"metric", "word"}
            and after
            and after.kind == "cop"
        ) or (word == "own"):
            t.kind = "word"  # "Interest paid was" names a different measure.
        elif t.kind == "by" and solid and solid.kind == "period":
            t.kind = "word"
        elif t.kind == "vs" and not (
            solid
            and solid.kind in _FIGURES | {"period", "metric", "ago", "cop", "bound"}
        ):
            t.kind = "word"
        elif word in {"generated", "spent"}:
            if (
                (after and after.kind == "metric")
                if word == "spent"
                else (i and tokens[i - 1].kind == "metric")
            ):
                t.kind = "word"
    return tokens


_LINKS = {"by", "with", "for", "in", "on", "from", "to", "of", "at"}


def _words(tokens, text, links=False):
    """Unknown wording, with neighbouring Chinese characters joined.

    `links` keeps prepositions: deposits by banks are not deposits with banks.
    """
    out, last = [], None
    for i, t in enumerate(tokens):
        joins = links and t.text.lower() in _LINKS
        if joins and any(n.kind == "word" for n in tokens[:i]):
            follow = next((n for n in tokens[i + 1 :] if n.kind != "light"), None)
            joins = follow is not None and follow.kind == "word"
        else:
            joins = False
        if t.kind not in {"word", "quote"} and not joins:
            continue
        word = re.sub(r"['’]s$", "", t.text.lower())
        if last and last.end == t.start and re.match(f"[{_CJK}]", word):
            out[-1] += word
        else:
            out.append(word)
        last = t
    return out


def _role(pre, post, unit, last):
    """Decide level or change from the words around a figure.

    Returns role, sign, trend, prior, trouble and the direction words it used.
    """
    kinds = [t for t in pre if t.kind in {
        "from", "to", "vs", "by", "dir", "noun", "cop", "metric", "figure"}]  # fmt: skip
    near = kinds[-1] if kinds else None
    used = [t for t in pre if t.kind == "dir"]
    turns = [t.data for t in used]
    nouns = [t.data for t in pre if t.kind == "noun"]
    turn = turns[-1] if turns else 0
    if near and near.kind in {"from", "vs"}:
        return "level", 1, 0, True, "", []
    if len(set(turns)) > 1:
        return "level", 1, 0, False, "Two directions are given for one figure.", used
    if near and near.kind == "to":
        # "Growth slowed to 5%" states a change and which way it moved.
        role = "change" if nouns else "level"
        return role, nouns[-1] if nouns else 1, turn, False, "", used
    if nouns and turns:
        return "change", 1, 0, False, "This is a change in a growth rate.", used
    if near and near.kind in {"dir", "by"} and turn:
        return "change", turn, 0, False, "", used
    if near and near.kind == "by":
        return "change", 1, 0, False, "The direction of this change is not clear.", used
    if nouns:
        return "change", nouns[-1], 0, False, "", used
    behind = [t for t in post if t.kind not in {"light", "basis", "soft"}]
    follow = behind[0] if behind else None
    # In "SGD 5 million up 3%" the direction belongs to the next figure.
    if follow and follow.kind in {"noun", "dir"} and (last or len(behind) > 1):
        return "change", follow.data, 0, False, "", [*used, follow]
    if follow and follow.kind == "metric" and unit == "percent":
        rest = post[post.index(follow) + 1 :]
        if rest and rest[0].kind == "noun":
            return "change", rest[0].data, 0, False, "", used
    return "level", 1, turn, False, "", used


def _segments(tokens):
    out, cause = [[]], [False]
    for t in tokens:
        if t.kind in {"sep", "cause"}:
            out.append([])
            cause.append(t.kind == "cause")
            if t.kind == "cause":
                out[-1].append(Token("light", t.start, t.end, t.text))
        else:
            out[-1].append(t)
    return [(seg, why) for seg, why in zip(out, cause, strict=True) if seg]


def _parse(text, start, end, subject, carried=None):
    """Return (facts, unread, periods) for one passage."""
    tokens = _tokens(text, start, end, subject)
    if any(t.kind == "quote" for t in tokens):
        for t in tokens:
            if t.kind == "word" and _ATTRIBUTION.match(t.text):
                t.kind = "light"
    named = next((t for t in tokens if t.kind == "metric"), None)
    unnamed = named is None
    facts, unread, stated = [], [], []
    metric, scope, lead, clause_period, base_named = None, [], [], "", ""
    clause, open_metric, pending, told = [], False, [], ""
    if carried and _PRONOUN.match(text[start:end]):
        if not any(t.kind == "metric" for t in tokens):
            name, scope = carried.metric, list(carried.scope)
            metric = (name, 1, name)
            told = carried.period

    def note(seg):
        while seg and seg[0].kind in {"light", "cop"} and seg[0].text in ".!。！:：":
            seg = seg[1:]
        while seg and seg[-1].kind == "light" and not seg[-1].text.isalnum():
            seg = seg[:-1]
        if any(t.kind not in {"light", "quote", "cop"} for t in seg):
            unread.append((seg[0].start, seg[-1].end))

    for seg, cause in _segments(tokens):
        for t in seg:
            # A bare number with no metric near it is a word, not a figure.
            if t.kind == "figure" and _bare(t.data) and not metric:
                if not any(m.kind == "metric" for m in seg):
                    t.kind = "word"
        figures = [t for t in seg if t.kind in {"figure", "bracketed", "unclear"}]
        metrics = [t for t in seg if t.kind == "metric"]
        periods = [t for t in seg if t.kind == "period"]
        words = _words(seg, text, links=unnamed)
        soft = [t for t in seg if t.kind == "soft"]
        if not figures:
            if metrics:
                if open_metric and metric:
                    lead.append(metric[2])
                extra = [t.text.lower() for t in metrics[:-1]]
                metric = (*metrics[-1].data, metrics[-1].text.lower())
                scope, lead = lead + extra + words, []
                if periods:
                    clause_period = periods[-1].data
                    stated += [t.data for t in periods]
                if clause:
                    note(seg)
                clause, open_metric = [], True
                pending = [t for t in seg if t.kind == "dir"]
                open_seg = seg
            elif clause:
                span = (seg[0].start, seg[-1].end)
                if words or soft or any(t.kind in {"dir", "noun"} for t in seg):
                    wide = _QUALIFIES.match(text[seg[0].start : end])
                    for fact in clause if wide else clause[-1:]:
                        fact.after.append((tuple(words), span, cause))
                elif periods:
                    if any(f.period for f in clause) or len(periods) > 1:
                        unread.append(span)
                    else:
                        for fact in clause:
                            fact.period, fact.period_from = periods[0].data, "stated"
                stated += [t.data for t in periods]
            else:
                lead += words
                if any(t.kind == "vs" for t in seg):
                    base_named = periods[-1].data if periods else ""
                elif periods:
                    clause_period = periods[-1].data if len(periods) == 1 else ""
                    stated += [t.data for t in periods]
                pending += [t for t in seg if t.kind == "dir"]
            continue
        own = bool(metrics)
        if clause and _QUALIFIES.match(text[seg[0].start : end]):
            for fact in clause:
                fact.after.append((tuple(words), (seg[0].start, seg[-1].end), "figure"))
        if own:
            if open_metric and metric:
                lead.append(metric[2])
            # In "cash dividends of" only one name is the metric. Keep the other.
            ahead = [t for t in metrics if t.start < figures[0].start]
            chief = ahead[-1] if ahead else metrics[-1 if len(figures) == 1 else 0]
            spare = ahead[:-1] if ahead else [t for t in metrics if t is not chief]
            if ahead or len(figures) == 1:
                lead += [t.text.lower() for t in spare]
            scope, lead, clause = lead + words, [], []
            extra = scope
        else:
            extra = scope + lead + words
            lead = []
        open_metric = False
        if metric is None and not metrics:
            metric_here = None
        else:
            metric_here = metric
        before = [t for t in periods if t.start < figures[0].start]
        linked = {"from", "vs"}
        solid = [t for t in seg if t.kind != "light"]
        based = [
            t for n, t in enumerate(solid)
            if t.kind == "period" and n and solid[n - 1].kind in linked
        ]  # fmt: skip
        used, dated = [], []
        for i, fig in enumerate(figures):
            low = figures[i - 1].end if i else seg[0].start
            high = figures[i + 1].start if i + 1 < len(figures) else seg[-1].end
            pre = [t for t in seg if low <= t.start < fig.start]
            post = [t for t in seg if fig.end <= t.start < high]
            here = [t for t in metrics if t.start < fig.start]
            chosen = here[-1] if here else (chief if own else None)
            if chosen:
                metric_here = (*chosen.data, chosen.text.lower())
                metric = metric_here
            context = [t for t in seg if t.start < fig.start and t.kind != "metric"]
            if not i:
                context, pending = pending + context, []
            elif facts[-1].prior and any(t.kind == "to" for t in pre):
                # "fell from A to B": the direction describes B.
                context = [t for t in seg if t.start < low and t.kind == "dir"] + pre
            else:
                context = pre
            value, step, unit, currency, problem = _quantity(fig.data)
            role, sign, trend, prior, trouble, words_used = _role(
                context, post, unit, i + 1 == len(figures)
            )
            used += words_used
            if any(t.kind == "bound" for t in pre) or _BOUNDED.match(
                text[fig.end : end]
            ):
                trouble = trouble or "This is a limit, not an exact figure."
            if role == "change" and _PACE.match(text[fig.end : end]):
                trouble = trouble or "This is an average yearly rate."
            if fig.kind == "bracketed":
                if unit in {"money", "amount", "number"} and value > 0:
                    value = -value
                else:
                    problem = "Brackets here may mean a negative or an aside."
            elif fig.kind == "unclear":
                problem = "Brackets here may mean a negative or an aside."
            name, loss = (metric_here[0], metric_here[1]) if metric_here else ("", 1)
            kind = METRICS[name][0] if name else ""
            better = any(t.text.lower().startswith("improv") for t in words_used)
            if trend and role == "level":
                if better and name in _LESS_IS_BETTER:
                    trouble = trouble or "The direction of “improved” is not clear."
                elif loss < 0 and not better:
                    trend = -trend  # A wider loss is a lower result.
            signed = fig.data["sign"] and fig.data["sign"].strip()
            if role == "level" and signed and not prior and clause and not own:
                if unit == "points" or (unit == "percent" and kind != "rate"):
                    role = "change"  # "(+7.8% YoY)" after an amount
            if (
                role == "level"
                and clause
                and clause[-1].role == "change"
                and unit == clause[-1].unit
                and kind != "rate"
                and any(t.kind == "basis" for t in post)
            ):
                # "Rose 22% year on year and 6% quarter on quarter"
                role, sign = "change", -1 if clause[-1].value < 0 else 1
            if loss < 0:
                if value < 0 or (role == "change" and unit != "percent"):
                    trouble = trouble or "A negative on a loss can be read two ways."
                if role == "level":
                    value = -value
            if role == "change":
                if value < 0 and sign < 0:
                    trouble = trouble or "The sign and the wording may cancel out."
                elif value < 0 and any(t.kind == "dir" for t in context):
                    trouble = trouble or "The sign and the wording disagree."
                value *= sign
            # Units that do not fit the metric are not interpreted.
            if name and not trouble:
                if _PER_SHARE.match(text[fig.end : end]):
                    # "Dividends of SGD 0.45 per share"
                    if name in _EACH and role == "level":
                        name, kind = _EACH[name], "per share"
                        extra = [w for w in extra if w not in _UNIT_WORDS]
                    elif kind != "per share":
                        trouble = "This is an amount per share."
                if unit == "percent" and re.match(
                    r"\s*(?:of|的)\s", text[fig.end : end]
                ):
                    trouble = "This is a share of another figure."
                elif (
                    unit in {"percent", "points"} and role == "level" and kind != "rate"
                ):
                    trouble = "A percentage of what is not stated."
                elif kind == "rate" and role == "level" and unit not in {"percent"}:
                    trouble = "The unit is missing or does not fit this metric."
                elif kind == "multiple" and unit == "number":
                    unit = "multiple"
                elif kind == "multiple" and unit not in {
                    "multiple",
                    "percent",
                    "points",
                }:
                    trouble = "The unit does not fit this metric."
                elif unit == "multiple" and kind != "multiple":
                    trouble = "A multiple does not fit this metric."
                elif kind == "count" and unit in {"number", "amount"}:
                    unit = "count"
                elif kind not in {"count", "multiple"} and unit == "number":
                    trouble = "The figure has no unit."
            if unit == "amount":
                unit = "money"
            if (
                i
                and any(t.kind == "to" for t in pre)
                and not any(
                    t.kind == "from" for t in seg if t.start < figures[i - 1].start
                )
                and facts
                and facts[-1].role == role == "level"
            ):
                trouble = trouble or "This may be a range."
                facts[-1].problem = facts[-1].problem or trouble
            # Period: next to the figure, then before it, then from the clause.
            period, source = "", ""
            basis = next(
                (t.data for t in [*post, *reversed(pre)] if t.kind == "basis"), ""
            )
            if base_named and not prior:
                basis, base_named = basis or f"vs {base_named}", ""
            for t in post:
                if t.kind == "period":
                    if t in based and not prior:
                        dated.append(t)
                        basis = basis or f"vs {t.data}"
                    elif not period:
                        dated.append(t)
                        period, source = t.data, "stated"
            near = [t for t in pre if t.kind == "period"] or (before if not i else [])
            dated += near
            if not period and near:
                link = [t for t in context if t.kind in linked]
                if near[-1] in based and role == "level" and not words_used:
                    prior = True  # "Against 2024 revenue of A, 2025 revenue was B"
                if near[-1] in based and not prior:
                    basis = basis or f"vs {near[-1].data}"
                    near = [t for t in near if t not in based]
                if (
                    near
                    and prior
                    and near[-1] not in based
                    and (link and near[-1].start < link[-1].start)
                ):
                    # "In 2025 revenue rose from A to B": 2025 is the period of B.
                    clause_period = near[-1].data
                elif near:
                    period, source = near[-1].data, "stated"
            ago = any(t.kind == "ago" for t in post + pre)
            anchor = next((f for f in reversed(clause) if not f.prior), None)
            if ago or (prior and not period):
                now = clause_period or (anchor.period if anchor else told)
                now = now or next((t.data for t in before if t not in based), "")
                prior = True
                # "From SGD 4 million" in a quarter could mean either comparison.
                if now and (ago or period_shape(now)[0] == "year"):
                    period, source = earlier(now), "implied"
                else:
                    period, source = "", ""
            elif not period:
                period = clause_period or (anchor.period if anchor else "")
                source = "stated" if period else ""
            if own and not i and not prior:
                leading = [t for t in before if t not in based]
                clause_period = leading[-1].data if leading else clause_period
            if basis.startswith("vs "):
                basis = "yoy" if period and basis[3:] == earlier(period) else basis
            twin = anchor and anchor.metric == name and anchor.role == role
            if (
                twin
                and period
                and (
                    period == earlier(anchor.period)
                    or (not anchor.period and source == "stated")
                )
            ):
                prior = True  # "SGD 5 million (FY2024: SGD 4 million)"
            if period and not prior:
                stated.append(period)
            fact = Fact(
                text[fig.start : fig.start + len(fig.text)],
                (fig.start, fig.start + len(fig.text)),
                (start, end),
                name,
                role,
                value,
                step,
                unit,
                currency,
                period,
                source,
                basis if role == "change" or kind == "rate" else "",
                trend,
                prior,
                any(t.kind == "approx" for t in pre[-2:] + post[:1]),
                tuple(extra),
                problem=problem or trouble,
                loss=loss < 0 and role == "change",
                label="" if name else " ".join(extra),
            )
            facts.append(fact)
            clause.append(fact)
        # "SGD 5 million, down from SGD 6 million" says how the first figure moved.
        spare = [t for t in seg if t.kind == "dir" and t not in used]
        anchor = next((f for f in reversed(clause) if not f.prior), None)
        for t in spare:
            turn = -t.data if anchor and anchor.reversed_loss(metric) else t.data
            if not anchor or not clause[-1].prior:
                unread.append((t.start, t.end))
            elif anchor.role == "level" and anchor.trend in (0, turn):
                anchor.trend = turn
            elif anchor.role == "level" or (anchor.value < 0) == (t.data > 0):
                anchor.problem = anchor.problem or "Two directions are given."
        unread += [(t.start, t.end) for t in periods if t not in dated]
        for t in soft:
            unread.append((t.start, t.end))
        # Join "from A to B" and "A, compared with B" so growth can be recomputed.
        levels = [f for f in clause if f.role == "level"]
        now, then = [f for f in levels if not f.prior], [f for f in levels if f.prior]
        if len(now) == 1 and len(then) == 1:
            now[0].base = then[0]
            if not then[0].period and now[0].period:
                then[0].problem = then[0].problem or EARLIER
    if open_metric and facts:
        if (open_seg[0].start, open_seg[-1].end) not in unread:
            note(open_seg)
    if any(t.text.lower() in {"respectively", "respective"} for t in tokens) or (
        "分别" in text[start:end]
    ):
        for fact in facts:
            fact.problem = fact.problem or "A “respectively” list needs a reader."
    # "In Asia, revenue was A and net profit was B": the region covers both.
    if facts and named:
        ahead = [t for t in tokens if t.start < named.start]
        opening = _words(ahead, text)
        if len(opening) == 1 and all(
            t.kind == "word" or t.text.lower() in {"the", "its"} for t in ahead
        ):
            opening = []  # "Domestic revenue was A and overseas revenue was B"
        first = tuple(w for w in facts[0].scope if w not in {"basic", "diluted"})
        for fact in facts[1:]:
            if fact.metric and not fact.scope:
                fact.scope = first
            elif fact.metric and not set(opening) <= set(fact.scope):
                fact.scope = (*opening, *fact.scope)
    # "Total debt was A and cash was B at 31 December": the date covers both.
    closing = facts[-1] if facts and "had been" not in text[start:end] else None
    if closing and closing.period and closing.metric in _BALANCES:
        for fact in facts:
            if not fact.period and fact.metric in _BALANCES:
                fact.period, fact.period_from = closing.period, "stated"
    if not facts:
        if tokens and any(t.kind not in {"light", "quote", "period"} for t in tokens):
            unread = [(start, end)]
        stated = [t.data for t in tokens if t.kind == "period"]
    return facts, unread, stated


def _split(text):
    """Sentences and list items, plus line breaks that clearly end a statement."""
    for start, end in _passages(text):
        cut = seen = start
        solid = digits = False
        for m in re.finditer(
            r"(?<![ \t])[ \t]*\n[ \t]*(?=(\n)|[^\Wa-z\d_])", text[start:end]
        ):
            at = start + m.end()
            solid = solid or bool(text[seen:at].strip())
            digits = digits or bool(re.search(r"\d", text[seen:at]))
            seen = at
            if not solid:
                cut = at
            elif m.group(1) or digits:
                yield cut, at
                cut, solid, digits = at, False, False
        if text[cut:end].strip():
            yield cut, end


def _title(body, closed):
    """Return "list" or "heading" for a line that introduces what follows it."""
    if body[-1:] in ":：":
        return "list"
    short = len(body.split()) <= 8 and len(body) <= 60
    if body.startswith("#") or (closed and short and body[-1:] not in ".!?。！？;；"):
        return "heading"
    return ""


def _heading(text):
    """'FY2025 results' names a period and claims nothing."""
    return re.fullmatch(
        r"[\s#*:.：。]*(?:results|highlights|summary|key figures|业绩|摘要)?[\s*:.：。]*",
        _PERIOD.sub("", text),
        re.IGNORECASE,
    )


_PLAIN_HEADING, _LIST = 9, 100


def _depth(text, at):
    """Indentation of the line that holds the next word."""
    while at < len(text) and text[at].isspace():
        at += 1
    line = text.rfind("\n", 0, at) + 1
    return at - line


def issuer(source, report=""):
    """Return the company that the opening sentence is about, or "".

    Only the source can name it. A report about another company must not match.
    A name without a legal form may be a segment. It counts only if the report gives
    it before any figure, and nothing else suggests a group, a parent or another name.
    """
    m = _ISSUER.match(source)
    if not m:
        return ""
    name = m.group(m.lastgroup).strip()
    if _NOT_ISSUER.search(name) or _PLAIN.match(name) or _known(name):
        return ""
    others = _others(source, name)
    group = _GROUP.search(report.replace(name, "")) and not _GROUP.search(name)
    parent = _GROUP.search(source.replace(name, "")) or _PART.search(source)
    if group and (others or parent):
        return ""  # "Group revenue" may be the parent's.
    at = report.find(short_name(name, report) or name)
    before = _PERIOD.sub("", _QUOTED.sub("", report[: max(at, 0)]))
    named = at >= 0 and not re.search(r"\d", before)
    if m.lastgroup in {"legal", "cn"}:
        return name if named or not (others or _ISSUER.match(report)) else ""
    if not named or others or _GROUP.search(source):
        return ""
    if _GROUP.search(report) or _PART.search(report + source):
        return ""
    return name


def _others(source, name):
    """Does a later sentence report on some other name?"""
    starts = [
        m.end() for m in re.finditer(r"[.!?;,]\s+(?:and |while )?|[\n。；，]", source)
    ]
    found = (_ISSUER.match(source, at) for at in starts)
    return any(
        m and m.lastgroup in {"legal", "name", "cn"}
        and not m.group().strip().startswith(name)
        and not _known(m.group(m.lastgroup)) and not _PLAIN.match(m.group(m.lastgroup))
        for m in found
    )  # fmt: skip


def short_name(name, *texts):
    """ "Aster" for "Aster Works", if a text also uses it as a company name."""
    bare = re.sub(rf" {_LEGAL}$", "", name)
    if bare != name and " " in bare and any(bare in text for text in texts):
        return bare
    first = name.split()[0]
    if first == name or len(first) < 4 or _NOT_ISSUER.search(first):
        return ""
    used = re.compile(rf"(?<!\w){re.escape(first)}(?={_OWNS}|{_SAYS})")
    return first if any(used.search(text) for text in texts) else ""


def _known(name):
    return _PERIOD.match(name) or any(p.match(name) for p, _, _ in _METRIC_RE)


# A deliberately small Markdown table grammar. It is not a general-purpose
# Markdown parser: escaped pipes, inline markup and merged cells stay unread.
_PIPE = re.compile(r"\|")
_TABLE_RULE = re.compile(r":?-{3,}:?")
_TABLE_UNIT = re.compile(
    rf"(?P<currency>{_CODES})\s+(?P<scale>units?|thousands?|millions?|"
    r"billions?|trillions?|mn|bn|tn|mm)",
    re.IGNORECASE,
)
_TABLE_NUMBER = re.compile(
    r"(?:[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    r"|\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\))",
    re.ASCII,
)
_TABLE_NOTE = re.compile(r"\s*(?:notes?\b|footnotes?\b|\*|\[\d+\])", re.I)
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")
_TABLE_QUALIFIER = re.compile(
    r"\b(?:not|only|adjusted|preliminary|provisional|unaudited|restated|estimate[sd]?)\b",
    re.I,
)
_TABLE_INTRO = re.compile(
    r"\s+(?:reported|published|announced) (?:its |the )?(?:financial )?"
    r"(?:results|figures)\.?$",
    re.I,
)


def _cells(text, start, end):
    """Return trimmed cell spans, excluding optional outside pipes."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    if text[start : start + 1] == "|":
        start += 1
    if text[end - 1 : end] == "|":
        end -= 1
    cuts = [start - 1, *(m.start() for m in _PIPE.finditer(text, start, end)), end]
    spans = []
    for a, b in zip(cuts, cuts[1:]):
        a += 1
        while a < b and text[a].isspace():
            a += 1
        while b > a and text[b - 1].isspace():
            b -= 1
        spans.append((a, b))
    return spans


def _reading_blocks(text):
    """Split actual pipe tables away from prose, preserving original offsets.

    A table owns its adjacent caption, if any. Even unsupported tables are
    kept together so their headers/numbers cannot be read as stray prose.
    """
    if "|" not in text:
        for a, b in _split(text):
            yield a, b, None
        return
    lines, at, fence = [], 0, ""
    for line in text.splitlines(keepends=True):
        end = at + len(line)
        if mark := _FENCE.match(line.rstrip("\r\n")):
            if not fence:
                fence = mark[1]
            elif mark[1][0] == fence[0] and len(mark[1]) >= len(fence) and not mark[2].strip():
                fence = ""
        lines.append((at, end, bool(fence) or line.startswith(("    ", "\t"))))
        at = end
    pos = i = 0
    while i + 1 < len(lines):
        start, end, fenced = lines[i]
        a, b, _ = lines[i + 1]
        if "|" not in text[start:end] or "|" not in text[a:b]:
            i += 1
            continue
        rule = _cells(text, a, b)
        if len(rule) < 2 or not all(_TABLE_RULE.fullmatch(text[x:y]) for x, y in rule):
            i += 1
            continue
        header = _cells(text, start, end)
        j = i + 2
        while j < len(lines) and "|" in text[lines[j][0] : lines[j][1]]:
            j += 1
        stop = lines[j - 1][1]
        # A caption can be immediately above the header, with one blank line.
        caption = ""
        first = start
        k = i - 1
        if k >= 0 and not text[lines[k][0] : lines[k][1]].strip():
            k -= 1
        if k >= 0:
            ca, cb, caption_fenced = lines[k]
            candidate = text[ca:cb].strip()
            if (
                ca >= pos
                and candidate
                and len(candidate) <= LONGEST
                and not caption_fenced
                and "|" not in candidate
                and not _FENCE.match(candidate)
                and candidate[-1] not in ".!?。！？;；"
            ):
                first, caption = ca, candidate
                k -= 1
        # Keep the nearest preceding context unless it is clearly a neutral
        # introduction. A table can describe a different subject or a forecast.
        while k >= 0 and not text[lines[k][0] : lines[k][1]].strip():
            k -= 1
        prior = None
        if k >= 0 and lines[k][0] >= pos:
            prior = lines[k][:2]
        for x, y in _split(text[pos:first]):
            yield pos + x, pos + y, None
        rows = [(x, y, _cells(text, x, y)) for x, y, _ in lines[i + 2:j]]
        note = None
        k = j
        if k < len(lines) and not text[lines[k][0] : lines[k][1]].strip():
            k += 1
        if k < len(lines):
            x, y, _ = lines[k]
            body = text[x:y].strip()
            if (
                _TABLE_NOTE.match(body)
                or _CAVEAT.match(body)
                or _FRAME.search(body)
                or _FORWARD.search(body)
                or _TABLE_QUALIFIER.search(body)
            ):
                note = (x, y)
        fenced = fenced or any(f for _, _, f in lines[i + 1:j])
        yield first, stop, (caption, header, rule, rows, fenced, prior, note)
        pos, i = stop, j
    for x, y in _split(text[pos:]):
        yield pos + x, pos + y, None


def _table_label(label):
    """Separate an explicit currency/scale from a heading, never guess one."""
    label = label.strip().rstrip(":").strip()
    tail = re.search(r"\(([^()]*)\)$", label)
    unit = _TABLE_UNIT.fullmatch(tail[1] if tail else label)
    if not unit:
        return label, None
    currency = unit["currency"].upper()
    scale = unit["scale"].lower()
    power = _POWERS.get(scale.removesuffix("s"), 0)
    return (
        label[: tail.start()].strip() if tail else "",
        (_PREFIX.get(currency, currency), power),
    )


def _table_caption(caption, subject):
    """Only a named subject, periods and neutral headings are understood."""
    words, unit = _table_label(caption.lstrip("#").strip())
    if subject and (match := subject.match(words)):
        words = words[match.end() :].strip()
    words = _PERIOD.sub("", words)
    words = re.findall(r"[^\s,:]+", words)
    return all(_GENERIC.fullmatch(w) for w in words), unit


def _neutral_table_intro(text, subject):
    text = text.strip()
    if _table_caption(text, subject)[0]:
        return True
    name = subject.match(text) if subject else None
    return bool(name and _TABLE_INTRO.fullmatch(text[name.end():]))


def _read_table(text, start, end, table, subject, scope, frame):
    """Read money levels with explicitly dated columns and one currency/scale."""
    caption, header, rule, rows, fenced, prior, note = table
    unread = [(start, end)]
    if fenced or len(header) != len(rule) or not rows:
        return [], unread
    # The whole table is declined if a label could instead be a subheading.
    # This avoids mistaking a subtotal/segment/forecast for the company's figure.
    if any(mark in text[start:end] for mark in ("\\", "`", "<", ">")):
        return [], unread
    valid, title_unit = _table_caption(caption, subject)
    label, header_unit = _table_label(text[slice(*header[0])])
    if not valid or label.lower() not in {
        "", "item", "measure", "metric", "line item", "account"
    }:
        return [], unread

    columns = []
    for cell in header[1:]:
        label, column_unit = _table_label(text[slice(*cell)])
        period = _PERIOD.fullmatch(label)
        units = {u for u in (title_unit, header_unit, column_unit) if u is not None}
        if not period or not re.search(r"\d{4}", label) or len(units) != 1:
            return [], unread
        period = _period(period)
        if period_shape(period)[0] not in {"year", "quarter", "half", "partial"}:
            return [], unread
        columns.append((period, *units.pop()))
    if len({p for p, _, _ in columns}) != len(columns):
        return [], unread

    frames = [s for s in (frame, note) if s is not None]
    if prior and not _neutral_table_intro(text[slice(*prior)], subject):
        frames.append(prior)
    seen = set()
    facts, gaps = [], []
    for a, b, cells in rows:
        if len(cells) != len(header):
            return [], unread
        label = text[slice(*cells[0])]
        metric = next(
            (
                name for pattern, name, sign in _METRIC_RE
                if sign == 1 and METRICS[name][0] == "money" and pattern.fullmatch(label)
            ),
            None,
        )
        if not metric or metric in seen:
            return [], unread
        seen.add(metric)
        for span, (period, currency, power) in zip(cells[1:], columns):
            raw = text[slice(*span)]
            if len(raw) > 48 or not _TABLE_NUMBER.fullmatch(raw):
                if raw:  # Empty cells have no text to highlight.
                    gaps.append(span)
                else:
                    gaps.append((a, b))
                continue
            q = _QUANTITY.fullmatch(raw)
            if q is None:
                gaps.append(span)
                continue
            value, step, kind, _, problem = _quantity(q)
            if problem or kind != "number":
                gaps.append(span)
                continue
            facts.append(
                Fact(
                    raw, span, (a, b), metric, "level", value.scaleb(power),
                    step.scaleb(power), "money", currency=currency, period=period,
                    period_from="column", scope=scope,
                    frame=list(dict.fromkeys(frames)),
                )
            )
    return facts, gaps


def read(text, *, quotes=False, subject=(), exact=False):
    """Extract facts and list all wording that produced none."""
    found = []
    masked = text
    if quotes:
        for m in _QUOTED.finditer(text):
            inner = m.span(m.lastindex)
            body = m.group(m.lastindex)
            size = len(body.split()) + len(re.findall(f"[{_CJK}]", body)) // 2
            if size >= 4 or (size >= 2 and re.search(r"\d", body)):
                found.append(inner)
                masked = masked[: m.start()] + MASK * len(m.group()) + masked[m.end() :]
    size = len(masked)
    names = [re.escape(s.strip()) for s in subject if s.strip()]
    names = sorted(names, key=len, reverse=True)
    who = (
        re.compile(
            rf"(?:{'|'.join(names)})(?:['’]s?)?{_END}", 0 if exact else re.IGNORECASE
        )
        if names
        else None
    )
    facts, unread, periods, references, passages = [], [], [], [], []
    heads = []  # (rank, words) of the headings and list items above
    frame, previous, default, shifted, last_end = None, None, "", False, 0
    for start, end, table in _reading_blocks(masked):
        if table is not None:
            passages.append((start, end))
            while heads and heads[-1][0] >= _LIST - 1:
                heads.pop()
            new, gaps = [], [(start, end)]
            if not quotes:  # Only source tables are supported; report tables need review.
                new, gaps = _read_table(
                    masked, start, end, table, who,
                    tuple(w for _, words in heads for w in words), frame,
                )
            facts += new
            unread += gaps
            periods += [(period, start, False) for period in sorted({f.period for f in new})]
            previous, last_end = (start, end), end
            default, shifted = "", True
            frame = None
            continue
        bullet = _BULLET.match(masked, start, end)
        depth = _depth(masked, start)
        start = bullet.end() if bullet else start
        while start < end and masked[start].isspace():
            start += 1
        tail = end
        while end > start and masked[end - 1].isspace():
            end -= 1
        body = masked[start:end]
        passages.append((start, end))
        fresh = bool(re.search(r"\n[ \t]*\n", masked[last_end:start]))
        last_end = end
        if fresh:
            frame, shifted = None, False
        if len(body) > LONGEST or body.count("|") > 1:
            unread.append((start, end))
            continue
        if _LOCATOR.fullmatch(body):
            references.append((start, end))
            continue
        # A list ends at the first plain sentence, a nested item at its next sibling.
        while heads and heads[-1][0] >= (_LIST + depth if bullet else _LIST - 1):
            heads.pop()
        new, gaps, stated = _parse(
            masked, start, end, who,
            facts[-1] if facts and facts[-1].period_from != "column" else None,
        )
        title = ""
        if not new:
            closed = masked[end:tail] or end == size
            if not bullet:
                title = _title(body, closed)
            elif _depth(masked, tail) > depth and _BULLET.match(masked, tail):
                title = "item"
        plan = _FORWARD.search(body)
        # "Founded in 1999" says nothing about the figures around it.
        if new or not _ORIGIN.search(body):
            periods += [(p, start, bool(new) and not plan) for p in stated]
        if new:
            named = who and who.search(body) or _WHOLE_GROUP.search(body)
            if named:
                frame = None
            for fact in new:
                if not (fact.period or fact.prior) and default and not shifted:
                    if METRICS.get(fact.metric, ("",))[0] not in {"point", "count"}:
                        fact.period, fact.period_from = default, "heading"
                fact.scope = tuple(w for _, words in heads for w in words) + fact.scope
                if frame:
                    fact.frame.append(frame)
            shifted = shifted or any(p != default for p in stated)
            if not named and _FRAME.search(" ".join(new[0].scope)):
                frame = (start, end)
        else:
            results = (title or _RESULTS.search(body)) and not plan
            spans = [p for p in stated if period_shape(p)[0] != "date"]
            if results or (not plan and any(p.startswith("FY") for p in spans)):
                periods = [
                    (p, at, ok or (at == start and p in spans)) for p, at, ok in periods
                ]
            if results and len(set(spans)) == 1:
                default, shifted = spans[0], False
            if facts and previous and _CAVEAT.match(body):
                for fact in facts:
                    if fact.passage[0] >= previous[0]:
                        fact.frame.append((start, end))
            if title:
                frame = None
            elif _FRAME.search(body):
                frame = (start, end)
        if fresh or not previous:
            previous = (start, end)
        if title:
            words = _words(_tokens(masked, start, end, who), masked)
            words = [w for w in words if w.isalnum() and not _GENERIC.match(w)]
            if title == "heading":
                marks = len(body) - len(body.lstrip("#"))
                rank = marks or _PLAIN_HEADING
                # "Results" under "Asia" still belongs to Asia.
                keep = not words and not _WHOLE_GROUP.search(body) and not marks
                while heads and heads[-1][0] >= rank and not keep:
                    heads.pop()
            else:
                rank = _LIST + depth if bullet else _LIST - 1
            heads.append((rank, words))
        facts += new
        if new or not _heading(body):
            unread += gaps
    # The only period named can date the figures that follow it, not those before.
    only = periods[0][0] if len({p for p, _, _ in periods}) == 1 else ""
    since = min((at for _, at, ok in periods if ok), default=size)
    dated = {f.passage: f.period for f in facts if f.prior and f.period}
    for fact in facts:
        settled = only and since <= fact.passage[0]
        whole = _WHOLE & set(fact.scope)
        if (
            settled
            and not (fact.period or fact.prior)
            and (
                whole
                or METRICS.get(fact.metric, ("",))[0] not in {"point", "count"}
                and "had been" not in masked[slice(*fact.passage)]
                and dated.get(fact.passage, earlier(only)) == earlier(only)
            )
        ):
            fact.period, fact.period_from = only, "only"
        if period_shape(fact.period)[0] == "year":
            fact.scope = tuple(w for w in fact.scope if w not in _WHOLE)
    for fact in facts:
        fact.context = text
    return Reading(facts, unread, found, references, passages)
