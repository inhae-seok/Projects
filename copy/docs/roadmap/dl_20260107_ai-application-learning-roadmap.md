## AI 학습 로드맵

질문하신 내용(LLM, RAG, FastAPI, LTR)을 커버할 수 있는 단계별 학습 로드맵과 추천 자료를 정리해 드립니다.

### 1. LLM 애플리케이션 개발 (RAG & LangChain)
* "어떻게 GPT에게 내 데이터를 먹여서 똑똑하게 만들까?"에 대한 답입니다.
* 강의 (무료 & 최고 품질):
  - [DeepLearning.AI](http://deeplearning.ai/) [Short Courses](https://www.deeplearning.ai/short-courses/): 앤드류 응(Andrew Ng) 교수님 팀이 만든 1~2시간짜리 짧은 강의들입니다. 필수 수강을 추천합니다.
  - ChatGPT Prompt Engineering for Developers: 프롬프트 기초.
  - LangChain for LLM Application Development: 랭체인 기초.
  - Building Systems with the ChatGPT API: 시스템 구축 방법.
* 책 (한국어): 
  - [랭체인으로 만드는 인공지능 서비스]: LangChain의 거의 모든 기능을 코드 위주로 실습해볼 수 있습니다. 입문용으로 아주 좋습니다.
* 블로그/자료:
  - [OpenAI Cookbook](https://github.com/openai/openai-cookbook): OpenAI 개발자들의 바이블입니다. 임베딩, 검색, 추천 등 실제 코드가 다 있습니다. (강력 추천)
  - [테디노트 (Teddy Note) 유튜브/블로그]: 한국에서 LangChain 관련 자료를 가장 활발하게 올리는 분 중 하나입니다. 실습 코드가 매우 좋습니다.

### 2. 백엔드 및 API 개발 (FastAPI)
ML 모델을 웹 서비스로 서빙하기 위해 가장 많이 쓰는 프레임워크입니다.
* 공식 문서 (책보다 낫습니다):
  - [FastAPI 공식 문서](https://fastapi.tiangolo.com/ko/): FastAPI 문서는 개발자 사이에서 "책보다 친절한 문서"로 유명합니다. 튜토리얼을 처음부터 끝까지 한 번만 따라 해보셔도 감이 잡힙니다.
* 책:
  - [파이썬을 활용한 패스트API 웹 개발]: FastAPI의 기본부터 DB 연동, 비동기 처리, 배포까지 체계적으로 다룹니다.
  - 핵심 키워드: Pydantic (데이터 검증), Async/Await (비동기 처리), Dependency Injection (의존성 주입). 이 3가지만 알면 됩니다.

### 3. 검색 엔진 및 벡터 데이터베이스 (Vector Search)
pgvector나 시맨틱 검색의 원리를 이해하기 위한 자료입니다.
* 블로그 (개념 잡기용):
  - [Pinecone Learning Center](https://www.pinecone.io/learn/): 벡터 DB 회사인 Pinecone에서 운영하는데, 벡터 검색, 임베딩, RAG 개념 설명이 기가 막히게 잘 되어 있습니다. (영어지만 번역기 돌려 볼 가치가 있습니다)
* 책:
  - [AI-Powered Search (AI 기반 검색)]: 검색 엔지니어링의 교과서입니다. 키워드 검색(BM25)과 벡터 검색의 장단점, 하이브리드 검색 등을 깊이 있게 다룹니다.

### 4. 추천 시스템 및 LTR (Learning to Rank)
단순 검색을 넘어 "순위(Ranking)"를 매기는 머신러닝 기법입니다.
* 강의/아티클:
  - Medium의 "Learning to Rank 101" 시리즈: LTR의 개념(Pointwise, Pairwise, Listwise)을 수식 없이 이해하기 좋습니다.
  - Microsoft LightGBM 문서: 현업에서 LTR용으로 가장 많이 쓰는 LightGBM의 공식 가이드 중 'Ranking' 파트를 읽어보세요.
  - 키워드: LambdaRank, NDCG (평가 지표), Click-Through Rate (CTR) Prediction.

### 5. 워크플로우 자동화 (Airflow)
데이터 파이프라인을 관리하는 도구입니다.
* 책:
  - [Apache Airflow 기반의 데이터 파이프라인]: Airflow의 거의 모든 것을 다룹니다. DAG 작성법, 스케줄링 등을 배울 수 있습니다.
  - 실습: 책보다는 직접 로컬에 Docker로 Airflow를 띄워놓고, 간단한 Python 스크립트(예: "Hello World" 출력)를 1분마다 실행해보는 것이 가장 빠릅니다.


🚀 **추천 학습 순서 (Roadmap)**

지금 당장 업무나 프로젝트에 적용하셔야 한다면 아래 순서로 진행해 보세요.
1. FastAPI 공식 문서 튜토리얼 정주행 (3일): API 서버가 어떻게 돌아가는지 감을 잡습니다.
2. DeepLearning.AI의 LangChain 강의 수강 (2일): LLM을 어떻게 코드에 녹이는지 배웁니다.
3. OpenAI Cookbook의 'Embedding' & 'Recommendation' 파트 실습 (2일): 상품 추천 로직을 직접 짜봅니다.
4. (심화) LTR 개념 블로그 읽기 & LightGBM 실습: 랭킹을 정교화하는 법을 배웁니다.


## AI 학습 로드맵 - 2

### 무료 강의 (Video) ⭐️

DS 모델러에게 가장 추천하는 필수 코스 2가지입니다.

#### 1. [입문/실무] Andrew Ng의 DeepLearning.AI (단기 코스)
앤드류 응 교수님이 만든 1시간 내외의 짧은 무료 강의 시리즈입니다. **현재 프로젝트(LangChain, RAG)**와 직결됩니다.
* 추천 강의:

- ChatGPT Prompt Engineering for Developers: (프롬프트 엔지니어링의 정석)
- LangChain for LLM Application Development: (랭체인 창시자가 직접 강의)
- Building Systems with the ChatGPT API: (배치 처리, 검증 로직 등 실무 설계)
* 특징: 영어지만 자막이 있고, 주피터 노트북 환경을 제공해서 바로 코드를 돌려볼 수 있습니다.
* 링크: [DeepLearning.AI](http://deeplearning.ai/) [Short Courses](https://www.deeplearning.ai/short-courses/)


#### 2. [심화/원리] Andrej Karpathy의 "Let's build GPT"
전 테슬라 AI 디렉터이자 OpenAI 창립 멤버인 안드레이 카패시의 유튜브입니다.

* 내용: 밑바닥부터 코드로 GPT(Transformer)를 직접 구현합니다.
* 추천 이유: DS라면 "LLM이 그냥 블랙박스가 아니라, 결국 행렬 연산이구나"를 깨닫는 순간 실력이 급상승합니다.
* 링크: [Andrej Karpathy YouTube](https://www.youtube.com/@AndrejKarpathy)

### 2. 책 (Book) - 두고두고 볼 레퍼런스
한국어 번역서 중 실무에 바로 도움 될 만한 책을 골랐습니다.
#### 1) [입문/활용] 랭체인으로 만드는 인공지능 서비스
* 저자/출판사: 서지영 / 제이펍
* 내용: 현재 겪고 계신 LangChain, RAG(검색 증강 생성), 벡터 DB 구현 방법이 한글로 아주 친절하게 설명되어 있습니다. 당장 프로젝트 코드를 이해하고 수정하는 데 가장 큰 도움이 될 책입니다.
#### 2) [원리/구현] 거대 언어 모델 만들기 (Build a Large Language Model)
* 저자: 세바스찬 라슈카 (번역서 있음)
* 내용: LLM의 학습 과정부터 파인튜닝(Fine-tuning)까지 단계별로 다룹니다. 나중에 **"우리 회사만의 데이터로 모델을 학습시키고 싶다"**는 니즈가 생길 때 필수입니다.
#### 3) 웹사이트 & 문서 (Docs) - 가장 빠른 트렌드
기술이 너무 빨리 변해서(예: 2025년 GPT-5 등), 책보다는 공식 문서를 보는 습관이 중요합니다.

1. Hugging Face NLP Course (무료/한글 지원):
   - 지금 사용하시는 Reranker, Sentence-Transformers의 원리가 여기에 다 있습니다. Transformer 모델을 불러오고 다루는 법을 완벽하게 배울 수 있습니다.
   - 링크: [Hugging Face Course](https://huggingface.co/learn/nlp-course/ko/chapter1/1)
2. OpenAI Cookbook:
   - OpenAI API를 활용한 수백 가지 실전 코드(Batch API, 임베딩, 데이터 분석 등)가 모여 있는 깃허브입니다.
   - 링크: [OpenAI Cookbook](https://github.com/openai/openai-cookbook)


🚀 **추천 학습 로드맵 (DS 모델러용)**

현재 프로젝트를 진행하시면서 병행하기 좋은 순서입니다.
1. 이번 주말: DeepLearning.AI의 ChatGPT Prompt Engineering 강의 (1시간) 듣기. (프롬프트 작성법 바로 개선 가능)
2. 다음 주: Hugging Face Course의 Chapter 1~2 읽기. (Reranker 모델이 왜 tokenizer를 쓰는지 이해됨)
3. 그다음: "랭체인" 관련 책 한 권 사서 필요한 부분(RAG, Chain)만 골라 읽기.
4. 여유 될 때: Karpathy 유튜브 보면서 모델 내부 구조 파보시길 추천합니다.