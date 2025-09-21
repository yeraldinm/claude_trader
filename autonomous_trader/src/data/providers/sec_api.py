"""SEC EDGAR API client for regulatory filings."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import requests
import json

logger = logging.getLogger(__name__)


class SECFilingsClient:
    """Client for SEC EDGAR API to get company filings."""

    def __init__(self):
        self.base_url = "https://data.sec.gov/api/xbrl"
        self.user_agent = "AutonomousTradingSystem/1.0 (contact@example.com)"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.user_agent,
            'Accept-Encoding': 'gzip, deflate',
            'Host': 'data.sec.gov'
        })

    def _make_request(self, endpoint: str, **params) -> Dict[str, Any]:
        """Make API request to SEC EDGAR."""
        url = f"{self.base_url}/{endpoint}"

        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()

            return response.json()

        except requests.exceptions.RequestException as e:
            logger.error(f"SEC API request failed: {e}")
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON response from SEC API: {e}")
            return {}

    async def get_company_filings(
        self,
        cik: str,
        form_type: str = None,
        count: int = 10
    ) -> List[Dict[str, Any]]:
        """Get recent filings for a company by CIK."""
        try:
            # SEC API endpoint for company submissions
            url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"

            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request_from_url(url)
            )

            filings = data.get('filings', {}).get('recent', {})

            if not filings:
                return []

            # Parse filings data
            results = []
            for i in range(min(count, len(filings.get('accessionNumber', [])))):
                filing = {
                    'accession_number': filings.get('accessionNumber', [None])[i],
                    'form_type': filings.get('form', [None])[i],
                    'filing_date': filings.get('filingDate', [None])[i],
                    'report_date': filings.get('reportDate', [None])[i],
                    'acceptance_datetime': filings.get('acceptanceDateTime', [None])[i],
                    'act': filings.get('act', [None])[i],
                    'file_number': filings.get('fileNumber', [None])[i],
                    'film_number': filings.get('filmNumber', [None])[i],
                    'items': filings.get('items', [None])[i],
                    'size': filings.get('size', [None])[i],
                    'isXBRL': filings.get('isXBRL', [None])[i],
                    'isInlineXBRL': filings.get('isInlineXBRL', [None])[i],
                    'primaryDocument': filings.get('primaryDocument', [None])[i],
                    'primaryDocDescription': filings.get('primaryDocDescription', [None])[i]
                }

                # Filter by form type if specified
                if form_type and filing['form_type'] != form_type:
                    continue

                results.append(filing)

            return results

        except Exception as e:
            logger.error(f"Error getting filings for CIK {cik}: {e}")
            return []

    def _make_request_from_url(self, url: str) -> Dict[str, Any]:
        """Make request from a specific URL."""
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return {}

    async def get_company_facts(self, cik: str) -> Dict[str, Any]:
        """Get company facts data."""
        try:
            url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik.zfill(10)}.json"

            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request_from_url(url)
            )

            return data

        except Exception as e:
            logger.error(f"Error getting company facts for CIK {cik}: {e}")
            return {}

    async def search_company(self, company_name: str) -> List[Dict[str, Any]]:
        """Search for companies by name."""
        try:
            # Use SEC's company search endpoint
            url = "https://www.sec.gov/cgi-bin/browse-edgar"

            params = {
                'action': 'getcompany',
                'CIK': company_name,
                'type': '',
                'dateb': '',
                'owner': 'include',
                'count': '10'
            }

            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.session.get(url, params=params, timeout=30)
            )

            # Parse HTML response (simplified - would need proper HTML parsing)
            # This is a placeholder implementation
            return []

        except Exception as e:
            logger.error(f"Error searching for company {company_name}: {e}")
            return []

    async def get_cik_from_symbol(self, symbol: str) -> Optional[str]:
        """Get CIK from stock symbol."""
        try:
            # This would typically require a mapping file or API
            # For now, return None - in production, you'd maintain a symbol-to-CIK mapping
            logger.warning(f"CIK lookup not implemented for symbol: {symbol}")
            return None

        except Exception as e:
            logger.error(f"Error getting CIK for symbol {symbol}: {e}")
            return None

    async def get_insider_transactions(
        self,
        cik: str,
        count: int = 50
    ) -> List[Dict[str, Any]]:
        """Get insider trading transactions."""
        try:
            # SEC insider data API
            url = f"https://www.sec.gov/Archives/edgar/data/{cik.zfill(10)}/insider.xml"

            # This is a simplified implementation
            # In reality, you'd parse the XML and extract transaction data
            logger.info(f"Getting insider transactions for CIK {cik}")

            return []

        except Exception as e:
            logger.error(f"Error getting insider transactions for CIK {cik}: {e}")
            return []

    async def get_earnings_history(self, cik: str) -> List[Dict[str, Any]]:
        """Get historical earnings data."""
        try:
            facts = await self.get_company_facts(cik)

            earnings_data = facts.get('facts', {}).get('us-gaap', {})

            earnings_list = []

            # Extract earnings per share data
            if 'EarningsPerShareBasic' in earnings_data:
                eps_data = earnings_data['EarningsPerShareBasic']

                for period, data in eps_data.get('units', {}).get('USD per Share', []):
                    earnings_list.append({
                        'period': period,
                        'eps': data.get('val'),
                        'form': data.get('form'),
                        'filed': data.get('filed')
                    })

            return earnings_list

        except Exception as e:
            logger.error(f"Error getting earnings history for CIK {cik}: {e}")
            return []


class SECDataManager:
    """Manager for SEC data operations."""

    def __init__(self):
        self.client = SECFilingsClient()
        self._cik_cache: Dict[str, str] = {}
        self._cache_timeout = 86400  # 24 hours

    async def get_recent_filings(
        self,
        symbol: str,
        form_types: List[str] = None,
        days_back: int = 30
    ) -> List[Dict[str, Any]]:
        """Get recent SEC filings for a symbol."""

        if form_types is None:
            form_types = ['10-K', '10-Q', '8-K', 'S-1', 'S-3']

        try:
            cik = await self.client.get_cik_from_symbol(symbol)

            if not cik:
                logger.warning(f"No CIK found for symbol {symbol}")
                return []

            filings = []
            for form_type in form_types:
                recent_filings = await self.client.get_company_filings(
                    cik,
                    form_type=form_type,
                    count=5
                )
                filings.extend(recent_filings)

            # Filter by date
            cutoff_date = datetime.now() - timedelta(days=days_back)
            recent_filings = []

            for filing in filings:
                filing_date_str = filing.get('filing_date', '')
                try:
                    filing_date = datetime.strptime(filing_date_str, '%Y-%m-%d')
                    if filing_date >= cutoff_date:
                        recent_filings.append(filing)
                except ValueError:
                    continue

            return sorted(recent_filings, key=lambda x: x.get('filing_date', ''), reverse=True)

        except Exception as e:
            logger.error(f"Error getting recent filings for {symbol}: {e}")
            return []

    async def analyze_filing_impact(self, filing: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze the potential market impact of a filing."""

        form_type = filing.get('form_type', '')
        filing_date = filing.get('filing_date', '')
        description = filing.get('primaryDocDescription', '')

        impact_score = 0
        impact_reason = []

        # Score based on form type
        if form_type in ['10-K', '10-Q']:
            impact_score += 30
            impact_reason.append("Quarterly/Annual report")
        elif form_type == '8-K':
            impact_score += 50
            impact_reason.append("Current report - potentially market moving")
        elif form_type in ['S-1', 'S-3']:
            impact_score += 40
            impact_reason.append("Registration statement")

        # Analyze description for keywords
        description_lower = description.lower()
        high_impact_keywords = [
            'bankruptcy', 'merger', 'acquisition', 'lawsuit',
            'fda approval', 'clinical trial', 'earnings',
            'guidance', 'restructuring', 'dividend'
        ]

        for keyword in high_impact_keywords:
            if keyword in description_lower:
                impact_score += 20
                impact_reason.append(f"Contains keyword: {keyword}")

        # Time of day factor
        if filing_date:
            try:
                filing_time = datetime.strptime(filing_date, '%Y-%m-%d')
                # After-hours filings might have more impact
                if filing_time.hour >= 16:
                    impact_score += 10
                    impact_reason.append("After-hours filing")
            except ValueError:
                pass

        return {
            'filing': filing,
            'impact_score': min(impact_score, 100),
            'impact_level': 'High' if impact_score > 60 else 'Medium' if impact_score > 30 else 'Low',
            'reasons': impact_reason
        }

    def clear_cache(self):
        """Clear the CIK cache."""
        self._cik_cache.clear()
        logger.info("SEC data cache cleared")


# Global SEC data manager instance
sec_client = SECDataManager()
