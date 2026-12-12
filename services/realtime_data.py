"""
Investment Masters Handbook - 精簡實時數據管道

只獲取項目必需的宏觀和市場數據，避免冗餘數據

按需取得 VIX、CPI 和利率資料。缺少可核實本益比時不填值。
時效取決於觀察日期及快取期限，模組不會自行建立排程。
"""

import asyncio
import math
from datetime import date
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import json
from pathlib import Path
import os


class RealTimeDataPipeline:
    """精簡實時數據管道"""
    
    def __init__(self, cache_dir: str = ".cache/market_data", cache_ttl_hours: int = 24):
        """
        Args:
            cache_dir: 緩存目錄
            cache_ttl_hours: 緩存過期時間 (小時)
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl = timedelta(hours=cache_ttl_hours)
        self.session: Optional[aiohttp.ClientSession] = None
        
        # API Keys (從環境變量讀取)
        self.fred_api_key = os.getenv("FRED_API_KEY")
        self.observations = {}
        self.yahoo_finance_enabled = True  # yfinance 不需要 API key
        
        # 數據緩存
        self._cache: Dict[str, Any] = {}
        self._cache_timestamps: Dict[str, datetime] = {}
    
    async def start(self):
        """啟動數據管道"""
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
    
    async def stop(self):
        """停止數據管道"""
        if self.session:
            await self.session.close()
    
    async def get_all_features(self) -> Dict[str, float]:
        """
        獲取所有必需特徵 (用於 Policy Gate)
        
        Returns:
            特徵字典 {
                "vix": 15.2,
                "inflation": 3.2,
                "rates": 4.5,
                ...
            }
        """
        features = {}
        
        # 1. VIX (波動率) - 高優先級
        vix = await self.get_vix()
        if vix is not None:
            features["vix"] = vix
        
        # 2. 通膨 - 中優先級 (月度數據，可從緩存讀取)
        inflation = await self.get_inflation_rate()
        if inflation is not None:
            features["inflation"] = inflation
            features["inflation_yoy"] = inflation / 100
        
        # 3. 利率 - 高優先級
        rates = await self.get_federal_funds_rate()
        if rates is not None:
            features["rates"] = rates
            change = self._get_from_cache("rate_change_3m_bps")
            if change is not None:
                features["rate_change_3m_bps"] = change
        
        # 4. 國債收益率 (可選)
        treasury_10y = await self.get_treasury_yield("10Y")
        if treasury_10y is not None:
            features["treasury_10y"] = treasury_10y
        
        # 5. 市場估值 - 中優先級
        pe_ratio = await self.get_sp500_pe_ratio()
        if pe_ratio is not None:
            features["sp500_pe_ratio"] = pe_ratio
        
        return features
    
    # ============================================
    # VIX 波動率
    # ============================================
    async def get_vix(self) -> Optional[float]:
        """
        獲取 VIX 波動率指數
        
        Returns:
            VIX 數值，例如 15.2
        """
        # 嘗試從緩存讀取
        cached = self._get_from_cache("vix")
        if cached is not None:
            return cached
        
        try:
            # 使用 yfinance 獲取 VIX
            import yfinance as yf
            loop = asyncio.get_event_loop()
            vix_data = await loop.run_in_executor(
                None,
                lambda: yf.Ticker("^VIX")
            )
            
            # 獲取最新價格
            if hasattr(vix_data, 'history'):
                history = await loop.run_in_executor(
                    None,
                    lambda: vix_data.history(period="1d")
                )
                if not history.empty:
                    vix = float(history['Close'].iloc[-1])
                    if not math.isfinite(vix) or vix <= 0:
                        return None
                    self._save_to_cache("vix", vix, timedelta(minutes=5))
                    return vix
            
            # 備選：從快取文件讀取
            return self._load_from_file("vix.json")
            
        except Exception as e:
            print("VIX unavailable")
            return self._load_from_file("vix.json")  # 降級：使用本地緩存
    
    # ============================================
    # 通膨數據
    # ============================================
    async def _fred(self, series, *, monthly=False):
        """Request newest observations, never forward-fill a missing month."""
        if not self.fred_api_key or self.session is None:
            return {}
        params = dict(series_id=series, file_type="json", sort_order="desc",
                      limit=24 if monthly else 14, api_key=self.fred_api_key)
        try:
            url = "https://api.stlouisfed.org/fred/series/observations"
            async with self.session.get(url, params=params, allow_redirects=False) as response:
                if response.status != 200:
                    return {}
                payload = await response.json()
            today = date.today()
            rows = {}
            for item in payload.get("observations", []):
                try:
                    obs = date.fromisoformat(item["date"])
                    value = float(item["value"])
                except (KeyError, ValueError, TypeError):
                    continue
                if not math.isfinite(value) or obs > today:
                    continue
                if obs in rows and rows[obs] != value:
                    return {}
                rows[obs] = value
            if not rows or (today - max(rows)).days > (100 if monthly else 14):
                return {}
            return rows
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError, AttributeError):
            return {}

    async def _macro(self, series, monthly=True):
        key = f"fred_v2_{series}"
        cached = self._get_from_cache(key)
        if cached is None:
            rows = await self._fred(series, monthly=monthly)
            if not rows:
                disk = self._load_from_file(key + ".json")
                if not isinstance(disk, dict):
                    return None
                cached = disk
            else:
                latest = max(rows)
                def earlier(n):
                    y, m = divmod(latest.year * 12 + latest.month - 1 - n, 12)
                    return rows.get(date(y, m + 1, 1))
                value = rows[latest]
                cached = dict(date=latest.isoformat(), fetched_at=datetime.now().isoformat(),
                              value=value, change=None)
                if series == "CPIAUCSL":
                    prev = earlier(12)
                    if prev is None or prev <= 0 or value <= 0:
                        return None
                    cached["value"] = round((value / prev - 1) * 100, 8)
                elif series == "FEDFUNDS":
                    prev = earlier(3)
                    if prev is not None:
                        cached["change"] = round((value - prev) * 100, 6)
                self._save_to_cache(key, cached, self.cache_ttl)
                try:
                    self._save_to_file(key + ".json", cached)
                except OSError:
                    pass
        try:
            asof = date.fromisoformat(cached["date"])
            value = float(cached["value"])
            fetched = datetime.fromisoformat(cached["fetched_at"])
            if (not math.isfinite(value) or not 0 <= (date.today()-asof).days <= (100 if monthly else 14)
                    or not timedelta(0) <= datetime.now()-fetched < self.cache_ttl):
                return None
            if series == "FEDFUNDS":
                self._cache.pop("rate_change_3m_bps", None)
                if cached.get("change") is not None and math.isfinite(cached["change"]):
                    self._save_to_cache("rate_change_3m_bps", cached["change"], self.cache_ttl)
            self.observations[series] = {"observed": asof.isoformat(), "fetched": cached["fetched_at"]}
            return value
        except (KeyError, TypeError, ValueError):
            return None

    async def get_inflation_rate(self):
        """Percentage points, e.g. 6 means 6%. Policy uses inflation_yoy=0.06."""
        return await self._macro("CPIAUCSL")

    async def get_federal_funds_rate(self):
        return await self._macro("FEDFUNDS")

    async def get_treasury_yield(self, maturity="10Y"):
        series = {"10Y": "DGS10", "2Y": "DGS2", "3M": "DGS3MO", "30Y": "DGS30"}
        if maturity not in series:
            raise ValueError("unsupported maturity")
        return await self._macro(series[maturity], monthly=False)

    async def get_sp500_pe_ratio(self):
        # No verified earnings source is connected. Do not fabricate a P/E.
        return None

    def _get_from_cache(self, key: str) -> Optional[Any]:
        """從內存緩存讀取"""
        if key in self._cache:
            timestamp = self._cache_timestamps.get(key)
            if timestamp and datetime.now() < timestamp:
                return self._cache[key]
        return None
    
    def _save_to_cache(self, key: str, value: Any, ttl: timedelta):
        """保存到內存緩存"""
        self._cache[key] = value
        self._cache_timestamps[key] = datetime.now() + min(ttl, self.cache_ttl)
    
    def _save_to_file(self, filename: str, data: Any):
        """保存到文件緩存"""
        filepath = self.cache_dir / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump({
                "value": data,
                "timestamp": datetime.now().isoformat()
            }, f)
    
    def _load_from_file(self, filename: str) -> Optional[Any]:
        """從文件緩存讀取"""
        filepath = self.cache_dir / filename
        if filepath.exists():
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # 檢查是否過期
                    timestamp = datetime.fromisoformat(data["timestamp"])
                    if timedelta(0) <= datetime.now() - timestamp < self.cache_ttl:
                        return data["value"]
            except Exception:
                pass
        return None
    
    # ============================================
    # 手動更新緩存
    # ============================================
    async def refresh_all(self):
        """強制刷新所有數據"""
        print("🔄 刷新實時數據...")
        
        # 清空緩存
        self._cache.clear()
        self._cache_timestamps.clear()
        
        # 重新獲取
        features = await self.get_all_features()
        
        print(f"✅ 刷新完成，獲取 {len(features)} 個指標")
        for key, value in features.items():
            print(f"  - {key}: {value}")
        
        return features


# ============================================
# 全局實例
# ============================================
_pipeline: Optional[RealTimeDataPipeline] = None


def get_pipeline() -> RealTimeDataPipeline:
    """獲取全局數據管道"""
    global _pipeline
    if _pipeline is None:
        _pipeline = RealTimeDataPipeline()
    return _pipeline


async def get_market_features() -> Dict[str, float]:
    """便捷函數：獲取所有市場特徵"""
    pipeline = get_pipeline()
    await pipeline.start()
    try:
        return await pipeline.get_all_features()
    finally:
        await pipeline.stop()


# ============================================
# 命令行工具
# ============================================
if __name__ == "__main__":
    import asyncio
    
    async def main():
        pipeline = RealTimeDataPipeline()
        await pipeline.start()
        
        try:
            print("📊 獲取實時市場數據...\n")
            
            features = await pipeline.get_all_features()
            
            print("\n✅ 獲取成功:")
            for key, value in features.items():
                print(f"  {key}: {value}")
            
            print(f"\n💡 提示：數據已緩存到 .cache/market_data/")
            
        finally:
            await pipeline.stop()
    
    asyncio.run(main())
