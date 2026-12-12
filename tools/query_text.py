"""Normalize only the search copy. Preserve every user quotation and rule."""
import unicodedata

_TERMS = str.maketrans("續約凱勝邊際訂單邏輯繳稅動證週槓桿蹤費訪發緒極匯貶幾尋獨態繼裡雲編類佔併係倉個債價億優儲內兩務勢區問嗎國報場塊壓實寬對帳幣庫張強後應懼戶換損擔據擬擴數斷於時曆會東業構標機檔檢權殘決況淨減測準滯滿漢漲潤濟灣為熱營爭獲現產盤盪確穩競篩籌絡經維網緊線縮聯脹臺與萬藝藥虛號虧術觀觸評該誇認誤調護讀負財貨貪貴買資賣質購趨軟輕轉這進過達選還銀錢錯鍊鏈長開間階險響預領頭題額風餘麼點齊龍諾離估輸贏率託異", "续约凯胜边际订单逻辑缴税动证周杠杆踪费访发绪极汇贬几寻独态继里云编类占并系仓个债价亿优储内两务势区问吗国报场块压实宽对帐币库张强后应惧户换损担据拟扩数断于时历会东业构标机档检权残决况净减测准滞满汉涨润济湾为热营争获现产盘荡确稳竞筛筹络经维网紧线缩联胀台与万艺药虚号亏术观触评该夸认误调护读负财货贪贵买资卖质购趋软轻转这进过达选还银钱错炼链长开间阶险响预领头题额风余么点齐龙诺离估输赢率托异")

def search_text(text):
    value = unicodedata.normalize("NFKC", text or "").translate(_TERMS)
    for term, normalized in (("停损", "止损"), ("部位", "仓位"), ("通膨", "通胀"),
                             ("週期", "周期"), ("本益比", "市盈率"), ("现金流量", "现金流")):
        value = value.replace(term, normalized)
    return value.strip()
