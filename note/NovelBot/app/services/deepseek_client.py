import logging
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

from zhipuai import ZhipuAI

from ..config import settings

logger = logging.getLogger(__name__)


class GLMRateLimiter:
    """
    GLM API 简单限流器，基于时间窗口统计请求次数。
    """

    def __init__(self, max_per_minute: int) -> None:
        self._max_per_minute = max_per_minute
        self._timestamps: Deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        """
        阻塞当前线程直到满足每分钟请求上限的约束。
        """

        while True:
            with self._lock:
                now = time.time()
                cutoff = now - 60.0
                while self._timestamps and self._timestamps[0] < cutoff:
                    self._timestamps.popleft()

                if len(self._timestamps) < self._max_per_minute:
                    self._timestamps.append(now)
                    return

                wait_seconds = 60.0 - (now - self._timestamps[0])

            if wait_seconds > 0:
                time.sleep(min(wait_seconds, 1.0))


class GLMClient:
    """
    GLM API 客户端封装，负责请求发送、重试与结果解析。
    """

    def __init__(self) -> None:
        self._api_key = settings.glm_api_key
        self._base_url = settings.glm_base_url.rstrip("/")
        self._model = settings.glm_model
        self._timeout = settings.api_request_timeout
        self._max_retries = settings.api_max_retries
        self._rate_limiter = GLMRateLimiter(settings.max_requests_per_minute)
        
        # 使用智谱AI官方SDK
        self._client = ZhipuAI(api_key=self._api_key)

    def generate_text(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.9,
        max_tokens: int = 2048,
        stop: Optional[List[str]] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        调用 GLM Chat Completions 接口生成文本。
        """

        self._rate_limiter.acquire()
        start_ts = time.time()
        
        last_error: Optional[Exception] = None
        for attempt in range(1, self._max_retries + 1):
            try:
                logger.info(f"Calling GLM API, attempt {attempt}/{self._max_retries}")
                
                # 使用智谱AI SDK调用
                response = self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=False,
                )
                
                latency_ms = (time.time() - start_ts) * 1000.0
                logger.info(f"GLM API call successful, latency: {latency_ms:.2f}ms")
                
                # 解析响应
                content = response.choices[0].message.content
                
                if not content:
                    last_error = RuntimeError("Empty content in API response")
                    continue
                
                meta = {
                    "raw": response.model_dump(),
                    "latency_ms": latency_ms,
                    "request_id": response.id,
                    "usage": response.usage.model_dump() if response.usage else None,
                }
                
                logger.info(f"Extracted content length: {len(content)}")
                clean_text = self._clean_content(content)
                return clean_text, meta
                
            except Exception as exc:
                last_error = exc
                logger.error(f"GLM API call failed (attempt {attempt}): {exc}")
                
                backoff = min(2 ** attempt, 30)
                logger.info(f"Waiting {backoff}s before retry...")
                time.sleep(backoff)

        raise RuntimeError(f"GLM API 调用失败: {last_error}")

    def _clean_content(self, content: str) -> str:
        """
        对模型输出的文本进行基础清洗，去除特殊符号与多余空白。
        """

        if not content:
            return ""

        cleaned = content.replace("\r\n", "\n").replace("\r", "\n")
        cleaned = cleaned.replace("\u3000", " ").replace("\t", " ")
        while "  " in cleaned:
            cleaned = cleaned.replace("  ", " ")
        lines = [line.strip() for line in cleaned.split("\n")]
        return "\n".join(line for line in lines if line)


client = GLMClient()

