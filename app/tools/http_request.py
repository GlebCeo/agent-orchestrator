import httpx

async def http_request(url: str, method: str = "GET", params: dict = None, body: dict = None) -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.request(method.upper(), url, params=params, json=body)
            return {"status_code": r.status_code, "body": r.text[:3000]}
    except Exception as e:
        return {"error": str(e)}
