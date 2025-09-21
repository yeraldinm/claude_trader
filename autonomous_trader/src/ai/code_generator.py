"""Dynamic code generation agent for custom analysis."""

import asyncio
import logging
import re
import ast
import inspect
from datetime import datetime
from typing import Dict, Any, Optional, Callable, List
import textwrap

import anthropic
from config.settings import settings

logger = logging.getLogger(__name__)


class CodeGenerationError(Exception):
    """Exception for code generation errors."""
    pass


class SecurityError(Exception):
    """Exception for security violations in generated code."""
    pass


class CodingAgent:
    """Generates custom analysis code for specific trading scenarios."""

    def __init__(self):
        self.api_key = getattr(settings, 'anthropic_api_key', None) or 'demo_key'
        self.client = None
        self.model = "claude-3-5-sonnet-20241022"
        self._initialized = False

        # Try to initialize Anthropic client, but don't fail if credentials are missing
        try:
            if self.api_key != 'demo_key':
                self.client = anthropic.Anthropic(api_key=self.api_key)
                self._initialized = True
                logger.info("CodingAgent: Anthropic client initialized successfully")
            else:
                logger.warning("CodingAgent: API key not configured - running in demo mode")
        except Exception as e:
            logger.error(f"CodingAgent: Failed to initialize Anthropic client: {e}")
            logger.warning("CodingAgent: Running in demo mode without AI coding capabilities")

        # Security patterns to block
        self.dangerous_patterns = [
            r'import\s+os',
            r'import\s+sys',
            r'import\s+subprocess',
            r'import\s+shutil',
            r'exec\s*\(',
            r'eval\s*\(',
            r'__import__\s*\(',
            r'globals\s*\(\)',
            r'locals\s*\(\)',
            r'open\s*\(',
            r'file\s*\(',
            r'input\s*\(',
            r'raw_input\s*\(',
            r'compile\s*\(',
            r'getattr\s*\(.*getattr',
            r'setattr\s*\(.*setattr',
            r'delattr\s*\(',
            r'hasattr\s*\(',
        ]

        # Allowed imports
        self.allowed_imports = {
            'pandas', 'numpy', 'scipy', 'sklearn', 'datetime', 'math',
            'statistics', 'collections', 'itertools', 'functools',
            'typing', 'decimal', 'json', 're'
        }

    async def generate_analysis_code(
        self,
        analysis_request: str,
        data_context: Dict[str, Any],
        function_name: str = "custom_analysis"
    ) -> str:
        """Generate Python code for specific analysis needs."""

        prompt = self._build_code_generation_prompt(
            analysis_request, data_context, function_name
        )

        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=3000,
                    messages=[{"role": "user", "content": prompt}]
                )
            )

            generated_code = response.content[0].text
            return self._validate_and_sanitize_code(generated_code, function_name)

        except Exception as e:
            logger.error(f"Code generation error: {e}")
            raise CodeGenerationError(f"Failed to generate code: {e}")

    def _build_code_generation_prompt(
        self,
        analysis_request: str,
        data_context: Dict[str, Any],
        function_name: str
    ) -> str:
        """Build the code generation prompt."""

        return f"""
        You are an expert Python developer specializing in financial data analysis.
        Generate clean, efficient, and secure Python code for this analysis request:

        ANALYSIS REQUEST: {analysis_request}

        AVAILABLE DATA CONTEXT:
        {self._format_data_context(data_context)}

        REQUIREMENTS:
        - Create a function named '{function_name}'
        - Use only pandas, numpy, scipy, and standard library modules
        - Include comprehensive error handling and data validation
        - Add clear docstrings and comments
        - Return structured results (dict, DataFrame, or Series)
        - Code must be production-ready and secure
        - Function should accept **kwargs for flexibility
        - Include type hints for all parameters and return values
        - Handle edge cases (empty data, missing values, etc.)

        SECURITY CONSTRAINTS:
        - No file I/O operations
        - No network requests
        - No system command execution
        - No dynamic code execution (exec, eval)
        - No access to global or local scopes
        - Only import from allowed modules

        Generate the complete function with proper imports:

        ```python
        # Imports
        import pandas as pd
        import numpy as np
        from typing import Dict, Any, Optional, Union
        from datetime import datetime

        def {function_name}(data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
            \"\"\"
            Custom analysis function generated for: {analysis_request}

            Parameters:
            - data: Dictionary containing market data and analysis context
            - **kwargs: Additional parameters for analysis customization

            Returns:
            - Dictionary with analysis results and metadata
            \"\"\"
            try:
                # Your implementation here
                pass

            except Exception as e:
                return {{
                    'error': str(e),
                    'success': False,
                    'timestamp': datetime.now().isoformat()
                }}

        # Example usage:
        # result = {function_name}(market_data, param1=value1)
        ```
        """

    def _format_data_context(self, data_context: Dict[str, Any]) -> str:
        """Format data context for the prompt."""

        formatted = []
        for key, value in data_context.items():
            if isinstance(value, dict):
                formatted.append(f"- {key}: Dictionary with keys {list(value.keys())}")
            elif isinstance(value, list):
                formatted.append(f"- {key}: List with {len(value)} items")
            else:
                formatted.append(f"- {key}: {type(value).__name__}")

        return "\n".join(formatted)

    def _validate_and_sanitize_code(self, code: str, function_name: str) -> str:
        """Validate and sanitize generated code for security and correctness."""

        # Remove markdown code blocks if present
        code = re.sub(r'```python\s*', '', code)
        code = re.sub(r'```\s*$', '', code)

        # Security checks for dangerous patterns
        for pattern in self.dangerous_patterns:
            if re.search(pattern, code, re.IGNORECASE):
                raise SecurityError(f"Dangerous pattern detected: {pattern}")

        # Check for allowed imports only
        import_lines = [line.strip() for line in code.split('\n') if line.strip().startswith('import')]
        for line in import_lines:
            if 'import' in line:
                module = line.split('import')[1].strip().split()[0].split('.')[0]
                if module not in self.allowed_imports:
                    raise SecurityError(f"Disallowed import: {module}")

        # Syntax validation
        try:
            compile(code, f'<generated_{function_name}>', 'exec')
        except SyntaxError as e:
            raise CodeGenerationError(f"Invalid syntax in generated code: {e}")

        # Function existence check
        try:
            tree = ast.parse(code)
            functions = [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
            if function_name not in functions:
                raise CodeGenerationError(f"Generated code does not contain function '{function_name}'")
        except SyntaxError:
            raise CodeGenerationError("Generated code has syntax errors")

        return code

    async def execute_generated_code(
        self,
        code: str,
        data: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """Execute generated code safely."""

        try:
            # Create a restricted namespace
            namespace = {
                'pd': __import__('pandas'),
                'np': __import__('numpy'),
                'datetime': __import__('datetime'),
                'math': __import__('math'),
                'statistics': __import__('statistics'),
                'json': __import__('json'),
                're': __import__('re'),
            }

            # Execute the code
            exec(code, namespace)

            # Get the function
            if 'custom_analysis' not in namespace:
                raise CodeGenerationError("Generated code does not contain custom_analysis function")

            func = namespace['custom_analysis']

            # Execute the function
            result = func(data, **kwargs)

            return {
                'success': True,
                'result': result,
                'execution_time': datetime.now().isoformat(),
                'data_size': len(str(data))
            }

        except Exception as e:
            logger.error(f"Code execution error: {e}")
            return {
                'success': False,
                'error': str(e),
                'execution_time': datetime.now().isoformat()
            }

    async def generate_portfolio_analysis(self, portfolio_data: Dict[str, Any]) -> str:
        """Generate custom portfolio analysis code."""

        analysis_request = """
        Analyze portfolio performance and risk metrics including:
        - Portfolio return calculations
        - Risk-adjusted performance metrics
        - Sector allocation analysis
        - Position correlation analysis
        - Drawdown analysis
        - Performance attribution
        """

        return await self.generate_analysis_code(
            analysis_request,
            portfolio_data,
            "portfolio_analysis"
        )

    async def generate_technical_indicator(self, indicator_name: str, parameters: Dict[str, Any]) -> str:
        """Generate custom technical indicator code."""

        analysis_request = f"""
        Create a custom technical indicator '{indicator_name}' with the following parameters:
        {parameters}

        The indicator should:
        - Accept price data as pandas Series or DataFrame
        - Calculate the indicator values
        - Return results as a pandas Series or DataFrame
        - Handle edge cases and missing data
        - Include proper validation
        """

        return await self.generate_analysis_code(
            analysis_request,
            {'indicator_params': parameters},
            f"{indicator_name.lower()}_indicator"
        )

    async def generate_risk_assessment(self, risk_data: Dict[str, Any]) -> str:
        """Generate custom risk assessment code."""

        analysis_request = """
        Perform comprehensive risk assessment including:
        - Value at Risk (VaR) calculations
        - Stress testing scenarios
        - Correlation analysis
        - Liquidity risk assessment
        - Concentration risk analysis
        - Tail risk measures
        """

        return await self.generate_analysis_code(
            analysis_request,
            risk_data,
            "risk_assessment"
        )


class CodeAnalysisManager:
    """Manager for code generation and analysis."""

    def __init__(self):
        self.coding_agent = CodingAgent()
        self._generated_functions: Dict[str, Callable] = {}
        self._execution_history: List[Dict[str, Any]] = []

    async def generate_and_execute(
        self,
        analysis_request: str,
        data: Dict[str, Any],
        function_name: str = "custom_analysis",
        **kwargs
    ) -> Dict[str, Any]:
        """Generate code and execute it."""

        try:
            # Generate code
            code = await self.coding_agent.generate_analysis_code(
                analysis_request, data, function_name
            )

            # Execute code
            result = await self.coding_agent.execute_generated_code(
                code, data, **kwargs
            )

            # Store execution history
            self._execution_history.append({
                'timestamp': datetime.now(),
                'function': function_name,
                'success': result['success'],
                'execution_time': result.get('execution_time')
            })

            # Keep only last 100 executions
            if len(self._execution_history) > 100:
                self._execution_history = self._execution_history[-100:]

            return result

        except Exception as e:
            logger.error(f"Generate and execute error: {e}")
            return {
                'success': False,
                'error': str(e),
                'execution_time': datetime.now().isoformat()
            }

    def get_execution_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get execution history."""
        return self._execution_history[-limit:] if limit > 0 else self._execution_history

    def clear_history(self):
        """Clear execution history."""
        self._execution_history.clear()
        logger.info("Execution history cleared")


# Global coding agent instance
coding_agent = CodeAnalysisManager()
