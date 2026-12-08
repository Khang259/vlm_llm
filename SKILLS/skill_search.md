> For clean Markdown of any page on these docs, append `.md` to the page URL
> Full documentation index: https://you.com/docs/llms.txt
> Search over these docs using a free, read-only MCP server (it is the best way to pick the right API(s) for the job and understand how to use them): https://you.com/docs/_mcp/server
> Access web search, web fetch, and deep research tools using our product MCP server: https://api.you.com/mcp (use `/mcp/research` and `/mcp/finance` paths for Research and Finance Research respectively)
> Call live Web Search for free: append `?profile=free` to the MCP server path
> OpenAPI spec index: https://you.com/docs/openapi.json
> How to authenticate: https://you.com/docs/using-the-api/authentication
> Changelog: https://you.com/docs/changelog
> Full onboarding instructions for agents: https://you.com/SKILL.md

# Web Search API Overview

> **Tip**
>
> **Add You.com to your agent or IDE via MCP**—connect at `https://api.you.com/mcp`. Try search with no signup at `https://api.you.com/mcp?profile=free` (`you-search` and `you-discover`). Research and finance use `/mcp/research` and `/mcp/finance`, or `?tools=` on `/mcp`. [MCP Server guide →](/docs/agents/mcp-server)

> **Install the Docs MCP server**
>
> The Docs MCP server lets your agent search over the entirety of these docs. Free to use.
>
> Install `https://you.com/docs/_mcp/server`. See the [Docs MCP Server guide](/docs/agents/docs-mcp-server) to learn more.

---

## What Is the You.com Web Search API?

The You.com Web Search API delivers high-quality, [structured web and news results](https://you.com/resources/what-is-a-search-api-for-llms) optimized for programmatic access in AI applications. Designed for developers building RAG systems, AI agents, knowledge bases, and data-driven applications, our Web Search API returns clean, structured data with rich metadata—snippets by default, query-relevant highlights or full-page content on request.

If the job is a cited answer rather than raw results, or you already have URLs, [Choose the Right API](/docs/choose-the-right-api) maps those jobs to the Answer API, Research API, Extract API, and Finance Research API.

## Endpoints

Each API has its own endpoint. Every request sends your API key in the `X-API-Key` header, except Inference Router requests, which send it as `Authorization: Bearer`.

| API                  | Endpoint                                                                                                                             | Guide                                     | API reference                                                                       |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------- | ----------------------------------------------------------------------------------- |
| Web Search API       | `POST https://ydc-index.io/v1/search` (also `GET`)                                                                                   | [Overview](/docs/guides/search)           | [/v1/search](/docs/api-reference/search/v1-search)                                  |
| Inference Router API | `POST https://api.you.com/v1/chat/completions` (OpenAI-compatible) and `POST https://api.you.com/v1/messages` (Anthropic-compatible) | [Overview](/docs/guides/inference-router) | [/v1/chat/completions](/docs/api-reference/inference-router/create-chat-completion) |
| Extract API          | `POST https://ydc-index.io/v1/extract`                                                                                               | [Overview](/docs/guides/extract)          | [/v1/extract](/docs/api-reference/extract)                                          |
| Answer API           | `POST https://api.you.com/v1/answer`                                                                                                 | [Overview](/docs/guides/answer)           | [/v1/answer](/docs/api-reference/answer/v1-answer)                                  |
| Research API         | `POST https://api.you.com/v1/research`                                                                                               | [Overview](/docs/guides/research)         | [/v1/research](/docs/api-reference/research/v1-research)                            |
| Finance Research API | `POST https://api.you.com/v1/finance_research`                                                                                       | [Overview](/docs/guides/finance-research) | [/v1/finance_research](/docs/api-reference/finance-research/v1-finance_research)    |

The Inference Router, Answer, Research, and Finance Research APIs run only on `api.you.com`. Sending one of those paths to `ydc-index.io` returns `403` with `{"message": "Missing Authentication Token"}`, even when the key is valid.

## How It Works

The Web Search API processes your query and returns unified results from web and news sources in a single `results.web` array. Every result carries **core information**—URL, title, and description—and **rich metadata** such as publication dates, thumbnails, and favicons.

Pick the text level that matches your reader:

|                | Snippets                 | Highlights                       | Full page                             |
| -------------- | ------------------------ | -------------------------------- | ------------------------------------- |
| Returned by    | Default, no `extraction` | `extraction_mode: "highlights"`  | `extraction_mode: "full_page"`        |
| Response field | `snippets`               | `contents.highlights`            | `contents.markdown` / `contents.html` |
| Best for       | Rendering a results UI   | Grounding an agent or RAG prompt | Indexing or full-document analysis    |

Raw `POST /v1/search` returns `snippets` when you omit `extraction`. `you.search()` in the Python SDK 3.6.0 and later sends highlights and `knowledge="core"` when you omit both arguments. The [Web Search API Quickstart](/docs/guides/search/quickstart) shows `knowledge=None` and `extraction=None` for snippets.

When the question needs a live fact rather than passages—a price, a metric, a forecast—add `knowledge: "core"` for licensed data in `results.knowledge`. [Knowledge](/docs/guides/search/knowledge) covers what it returns.

Our classification system determines when to include news articles in `results.web` based on query intent.

## What You Get

Every search returns structured JSON with web results, plus knowledge results when you ask for them:

**Web results**

* Text per result—`snippets` by default, `contents.highlights` with `extraction_mode: "highlights"`
* News articles, ranked in alongside other results when the query has news intent
* Publication dates
* Thumbnail images and favicons for UI display

**Knowledge results** (when `knowledge: "core"` and the query matches)

* Licensed-data answers with provider attribution
* Omitted from the response when none are relevant

```json maxLines=20
{
  "results": {
    "web": [
      {
        "url": "https://example.com/article",
        "title": "Article Title",
        "description": "Brief description of the content",
        "snippets": [
          "Relevant excerpt from the page",
          "Another relevant passage"
        ],
        "thumbnail_url": "https://example.com/image.jpg",
        "page_age": "2025-11-15T10:30:00",
        "favicon_url": "https://example.com/favicon.ico"
      }
    ]
  },
  "metadata": {
    "search_uuid": "942ccbdd-7705-4d9c-9d37-4ef386658e90",
    "query": "your search query",
    "latency": 0.342
  }
}
```

---

## Features

| Feature                                                            | What it does                                                        |
| ------------------------------------------------------------------ | ------------------------------------------------------------------- |
| [Retrieve page content](/docs/guides/search/retrieve-page-content) | Highlights or full page Markdown/HTML per result                    |
| [News Results](/docs/guides/search/live-news)                      | News articles when the query has news intent                        |
| [Request Controls](/docs/guides/search/request-controls)           | Freshness, country, language, domains, pagination, safesearch       |
| [Search operators](/docs/guides/search/search-operators)           | `site:`, `filetype:`, `AND`, `OR`, `NOT`, `+`, and `-` in the query |

If you already have URLs and do not need to search first, use the [Extract API](/docs/guides/extract).

---

## Parameters

| Parameter                                 | Type                        | Description                                                                                                                                                                        |
| ----------------------------------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `query`                                   | string                      | Your search query (supports [search operators](/docs/guides/search/search-operators))                                                                                              |
| `count`                                   | integer                     | Max results returned (default 10, max 100)                                                                                                                                         |
| `freshness`                               | string                      | `day`, `week`, `month`, `year`, or date range                                                                                                                                      |
| `country`                                 | string                      | Country code (e.g., `US`, `GB`, `FR`)                                                                                                                                              |
| `language`                                | string                      | BCP 47 language code (e.g., `EN`, `JA`, `DE`)                                                                                                                                      |
| `offset`                                  | integer                     | For pagination (0-9)                                                                                                                                                               |
| `safesearch`                              | string                      | `off`, `moderate` (default), `strict`                                                                                                                                              |
| `knowledge`                               | string                      | `core`. Requests [knowledge results](/docs/guides/search/knowledge). POST only                                                                                                     |
| `extraction`                              | object                      | Content to extract per result. `extraction_mode` is `full_page` or `highlights`. POST only                                                                                         |
| `extraction.extraction_source`            | string                      | Where `full_page` content comes from: `blend` (default), `cache`, or `fetch`                                                                                                       |
| `extraction.full_page.extraction_formats` | array                       | `html`, `markdown`, or both. Defaults to `["markdown"]`                                                                                                                            |
| `crawl_timeout`                           | integer                     | Maximum crawl timeout in seconds (`1-60`, default `10`). Applies only when `extraction_mode` is `full_page`                                                                        |
| `include_domains`                         | string (GET) / array (POST) | Restrict results to these domains. GET: comma-separated string. POST: JSON array. Supports up to 500 domains                                                                       |
| `exclude_domains`                         | string (GET) / array (POST) | Exclude results from these domains. GET: comma-separated string. POST: JSON array. Supports up to 5000 domains                                                                     |
| `boost_domains`                           | string (GET) / array (POST) | Boost results from these domains without excluding other domains. GET: comma-separated string. POST: JSON array. Supports up to 500 domains. Cannot be used with `include_domains` |

[View full API reference](/docs/api-reference/search/v1-search)

Send parameters as a JSON body on `POST /v1/search`. Array fields are plain JSON arrays.

> **Note**
>
> `GET /v1/search` still works and existing integrations will keep running, but it will not receive new feature updates. New features will be added to `POST` only, and `extraction` and `knowledge` are only available there. On GET, domain filters must also fit in a single comma-separated query string value and are subject to URL length limits.

---

## Common Use Cases

### RAG (Retrieval-Augmented Generation)

Use highlights to provide context to your LLM without [hallucination](https://you.com/resources/ai-hallucination-prevention-guide). Request `extraction_mode: "highlights"` and read `contents.highlights`—the structured passages are ready to feed into a prompt. For search UIs that render results for a person, the default `snippets` array is the lighter fit.

#### [Deep Search template](/docs/examples/deep-search)

See a working app that uses multi-pass query expansion to surface more relevant results.

```python
from youdotcom import You
from youdotcom.models import Extraction, ExtractionMode

you = You()

def get_context(query):
    res = you.search(
        query=query,
        count=5,
        extraction=Extraction(extraction_mode=ExtractionMode.HIGHLIGHTS),
    )
    highlights = []
    if res.results and res.results.web:
        for result in res.results.web:
            if result.contents and result.contents.highlights:
                highlights.extend(result.contents.highlights)
    return "\n".join(highlights)

user_question = "What is the current state of quantum computing?"
context = get_context(user_question)

prompt = f"Based on this information:\n{context}\n\nAnswer: {user_question}"
```

### News monitoring & alerts

Track breaking news, competitor mentions, or industry trends. News articles appear in `results.web` when they're relevant. See [News Results](/docs/guides/search/live-news).

### Knowledge base construction

Use [full page extraction](/docs/guides/search/retrieve-page-content) to build knowledge bases with full-page content in clean Markdown.

---

## Best Practices

### 1. Implement caching

Cache frequent queries to reduce API calls and improve response times. Consider a 5-15 minute TTL for most use cases.

### 2. Handle empty results

Always check whether the `results.web` array is empty before processing:

```python
if res.results and res.results.web:
    for result in res.results.web:
        process(result)
else:
    handle_no_results()
```

### 3. Use appropriate count values

* For RAG: `count=5-10` is usually sufficient
* For UI display: `count=20-50` for pagination
* For data gathering: `count=100` (max) for comprehensive coverage

### 4. Use search operators and query parameters

Use [search operators](/docs/guides/search/search-operators) and [request controls](/docs/guides/search/request-controls) to reduce noise and get more relevant results.

---

## Pricing

**\$5.00 per 1,000 calls** (up to 100 results per call)

See the [Billing page](/docs/administration/billing#web-search-api) for complete pricing details.

Agents can also pay per call without an account. `GET /v1/search` and both verbs of `/v1/agents/search` accept [machine payments](/docs/administration/machine-payments), settling each request in USDC from a funded wallet instead of drawing down credits.

**What's included:**

* Web and news results in a single unified request
* Up to 100 results per call
* [Knowledge](/docs/guides/search/knowledge) results from licensed data providers at no extra cost
* LLM-ready text excerpts with rich metadata
* Country, language, recency, domain and more targeting filters

**Full page extraction add-on—\$1.00 per 1,000 pages fetched live**

Full page content via `extraction_mode: "full_page"` (HTML, Markdown, or both) is billed separately from the base Web Search API rate. Only pages crawled live are billed, so what you pay depends on `extraction_source`: `fetch` crawls every result, `blend` (the default) charges only for the pages it could not serve from cache, and `cache` adds no extraction charge at all.

**Example:** A single call with `count=10` and `extraction_mode: "full_page"` returns 10 results—10 pages total. This call leaves `extraction_source` unset, so it runs `blend`. Say 2 of the 10 pages are already cached and the other eight are crawled live.

| Line item                          | Calculation              | Cost        |
| ---------------------------------- | ------------------------ | ----------- |
| Web Search API call                | 1 call × \$5.00 / 1,000  | \$0.005     |
| Full page extraction, crawled live | 8 pages × \$1.00 / 1,000 | \$0.008     |
| Full page extraction, from cache   | 2 pages × \$0.00         | \$0.000     |
| **Total**                          |                          | **\$0.013** |

Cache coverage varies by query, so treat that split as one outcome rather than a rate to budget against. This call costs \$0.015 when all 10 pages are crawled live and \$0.005 with `extraction_source: "cache"`. See [Billing](/docs/administration/billing) for the full breakdown.

For volume discounts, annual pricing, or enterprise features, visit [you.com/pricing](https://you.com/pricing) or contact [api@you.com](mailto:api@you.com).

---

## Data Retention

Organizations operating under strict privacy, compliance, or security mandates can add Zero Data Retention (ZDR) to an enterprise agreement. ZDR restricts retention of Web Search API request and response content account-wide and requires no changes to your integration. See [Zero Data Retention](/docs/administration/zero-data-retention) for what it covers and how to enable it.

---

## FAQ

#### Can I use You.com alongside another web index?

Yes. Call the Web Search API next to the index you already use and combine or route results in your application. There is no exclusive-index requirement.

#### Can I use the APIs without an LLM?

Yes. The Web Search API and the Extract API return structured JSON—URLs, titles, snippets, and optional page text—so you can drive a search UI or a retrieval pipeline that never calls a model.

---

## Next Steps

#### [Quickstart](/docs/guides/search/quickstart)

Make your first Web Search API request

#### [API reference](/docs/api-reference/search/v1-search)

Explore the complete API documentation with all parameters and response schemas

#### [Retrieve page content](/docs/guides/search/retrieve-page-content)

Highlights vs. full page content per result

#### [How to Evaluate](/docs/guides/search/evaluate-us)

Benchmark retrieval quality, latency, and freshness