import requests
from bs4 import BeautifulSoup
import time
import random
from urllib.parse import quote
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import json
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import pandas as pd
from datetime import datetime
from .news_crawler import *



@dataclass
class SentimentNewsItem:
    """감성분석이 추가된 뉴스 아이템"""
    title: str
    description: str
    page: int
    sentiment_score: float = 0.0
    sentiment_label: str = ""
    confidence: float = 0.0

@dataclass 
class SentimentAnalysisResult:
    """감성분석 결과 데이터 클래스"""
    keyword: str
    total_news_count: int
    avg_sentiment_score: float
    positive_ratio: float
    negative_ratio: float
    neutral_ratio: float
    news_items: List[SentimentNewsItem]
    analysis_summary: str

class FinBERTSentimentAnalyzer:
    """FinBERT를 이용한 금융 뉴스 감성분석기"""
    
    def __init__(self, model_name: str = "ProsusAI/finbert"):
        print("FinBERT 감성분석기 초기화 중...")
        self.model_name = model_name
        
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
            self.model.to(self.device)

            self.model.eval()

            print(f"모델 로드 완료 (Device: {self.device})")
        except Exception as e:
            print(f"모델 로드 실패: {e}")
            raise
        
        # 감성 라벨 매핑 (FinBERT 기준)
        self.label_mapping = {0: "negative", 1: "neutral", 2: "positive"}
    
    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """단일 텍스트의 감성분석"""
        try:
            # 텍스트 전처리
            text = text.strip()[:512]  # 최대 512 토큰
            
            # 토크나이징
            inputs = self.tokenizer(text, 
                                  return_tensors="pt", 
                                  truncation=True, 
                                  padding=True, 
                                  max_length=512)
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # 추론
            with torch.no_grad():
                outputs = self.model(**inputs)
                predictions = torch.nn.functional.softmax(outputs.logits, dim=-1)
            
            # 결과 처리
            scores = predictions.cpu().numpy()[0]
            predicted_class = int(torch.argmax(predictions, dim=-1).cpu().item())
            confidence = float(scores[predicted_class])
            
            # 감성 점수 계산 (-1 ~ 1 범위)
            sentiment_score = scores[2] - scores[0]  # positive - negative
            
            return {
                "sentiment_score": float(sentiment_score),
                "sentiment_label": self.label_mapping[predicted_class],
                "confidence": confidence,
                "positive_prob": float(scores[2]),
                "neutral_prob": float(scores[1]),
                "negative_prob": float(scores[0])
            }
            
        except Exception as e:
            print(f"감성분석 오류: {e}")
            return {
                "sentiment_score": 0.0,
                "sentiment_label": "neutral",
                "confidence": 0.0,
                "positive_prob": 0.33,
                "neutral_prob": 0.34,
                "negative_prob": 0.33
            }
    

    def analyze_news_list(self, news_items: List[NewsItem]) -> List[SentimentNewsItem]:
        """뉴스 리스트 전체에 대한 감성분석"""
        print(f"{len(news_items)}개 뉴스에 대한 감성분석 시작...")
        
        sentiment_news_items = []
        
        for i, news in enumerate(news_items, 1):
            # 제목과 설명을 합쳐서 분석
            analysis_text = f"{news.title}. {news.description}"
            sentiment_result = self.analyze_sentiment(analysis_text)
            
            sentiment_news = SentimentNewsItem(
                title=news.title,
                description=news.description,
                page=news.page,
                sentiment_score=sentiment_result['sentiment_score'],
                sentiment_label=sentiment_result['sentiment_label'],
                confidence=sentiment_result['confidence']
            )
            
            sentiment_news_items.append(sentiment_news)
            
            # 진행상황 출력
            label = sentiment_result['sentiment_label']
            score = sentiment_result['sentiment_score']
            print(f"  [{i:2d}/{len(news_items)}] [{label}:{score:+.2f}] {news.title[:40]}...")
        
        print("감성분석 완료")
        return sentiment_news_items



# ================== 챗봇 응답 클래스 ==================
class ClovaChatBot:
    """CLOVA API를 이용한 챗봇 클래스"""
    
    def __init__(self, api_key: str,  model_name: str = "HCX-005"):
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = "https://clovastudio.stream.ntruss.com/testapp/v3/chat-completions"
        self.url = f"{self.base_url}/{model_name}"
        
        # API 헤더
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',

            'Content-Type': 'application/json'
        }
    
    def create_sentiment_summary(self, keyword: str, sentiment_news_items: List[SentimentNewsItem]) -> SentimentAnalysisResult:
        """감성분석 결과 요약 생성"""
        if not sentiment_news_items:
            return SentimentAnalysisResult(
                keyword=keyword,
                total_news_count=0,
                avg_sentiment_score=0.0,
                positive_ratio=0.0,
                negative_ratio=0.0,
                neutral_ratio=0.0,
                news_items=[],
                analysis_summary="분석할 뉴스가 없습니다."
            )
        
        # 감성 통계 계산
        sentiment_scores = [item.sentiment_score for item in sentiment_news_items]
        sentiment_labels = [item.sentiment_label for item in sentiment_news_items]
        
        avg_sentiment = sum(sentiment_scores) / len(sentiment_scores)
        positive_count = sentiment_labels.count('positive')
        negative_count = sentiment_labels.count('negative')
        neutral_count = sentiment_labels.count('neutral')
        total_count = len(sentiment_news_items)
        
        positive_ratio = positive_count / total_count
        negative_ratio = negative_count / total_count
        neutral_ratio = neutral_count / total_count
        
        # 전체적인 감성 평가
        if avg_sentiment > 0.2:
            overall_sentiment = "긍정적"
        elif avg_sentiment < -0.2:
            overall_sentiment = "부정적"
        else:
            overall_sentiment = "중립적"
        
        # 요약 텍스트 생성
        analysis_summary = f"""
{keyword} 관련 뉴스 감성분석 결과:
- 전체 뉴스 수: {total_count}개
- 평균 감성점수: {avg_sentiment:.3f} (전체적으로 {overall_sentiment})
- 긍정 뉴스: {positive_count}개 ({positive_ratio:.1%})
- 부정 뉴스: {negative_count}개 ({negative_ratio:.1%})
- 중립 뉴스: {neutral_count}개 ({neutral_ratio:.1%})

주요 뉴스 헤드라인:
""" + "\n".join([f"- [{item.sentiment_label}] {item.title} {item.description}" for item in sentiment_news_items[:20]])
        
        return SentimentAnalysisResult(
            keyword=keyword,
            total_news_count=total_count,
            avg_sentiment_score=avg_sentiment,
            positive_ratio=positive_ratio,
            negative_ratio=negative_ratio,
            neutral_ratio=neutral_ratio,
            news_items=sentiment_news_items,
            analysis_summary=analysis_summary
        )
    
    def generate_response(self, sentiment_result: SentimentAnalysisResult, user_question: str) -> str:
        """감성분석 결과를 바탕으로 챗봇 응답 생성"""
        
        # 시스템 프롬프트 구성
        system_prompt = f"""
당신은 한국 주식시장과 기업분석 전문가입니다.
사용자는 '레포트'를 요청했으며 이 감성분석을 기반으로 답변을 작성합니다. 
아래는 '{sentiment_result.keyword}' 기업에 대한 최신 뉴스 Finbert 감성분석 결과입니다:

{sentiment_result.analysis_summary}
이 결과를 포함하는 최근 기업 관련 내용을 반드시 포함하여 사용자의 질문에 해당 기업 분석에 대한 답변을 해주세요.
"""
        
        # CLOVA API 요청 데이터
        request_data = {
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user", 
                    "content": user_question
                }
            ],
            "topP": 0.8,
            "topK": 0,
            "maxTokens": 1000,
            "temperature": 0.7,
            "repeatPenalty": 1.1,
            "stopBefore": []
        }
        
        try:
            print("챗봇 응답 생성 중...")
            response = requests.post(self.url, headers=self.headers, json=request_data)
            response.raise_for_status()
            
            result = response.json()
            chatbot_response = result['result']['message']['content']
            
            print("챗봇 응답 생성 완료")
            return chatbot_response
            
        except Exception as e:
            error_msg = f"챗봇 응답 생성 중 오류가 발생했습니다: {str(e)}"
            print(f"{error_msg}")
            return error_msg

# ================== 통합 시스템 클래스 ==================
class NewsAnalysisSystem:
    """뉴스 크롤링 + 감성분석 + 챗봇 통합 시스템"""
    
    def __init__(self, clova_api_key: str, finbert_model: str = "ProsusAI/finbert"):
        self.crawler = NaverNewsCrawler()
        self.sentiment_analyzer = FinBERTSentimentAnalyzer(finbert_model)
        self.chatbot = ClovaChatBot(clova_api_key)
    
    def analyze_and_chat(self, keyword: str, user_question: str, news_count: int = 20) -> str:
        """
        메인 함수: 뉴스 크롤링 → 감성분석 → 챗봇 응답
        
        Args:
            keyword: 검색할 기업/키워드
            user_question: 사용자 질문
            news_count: 크롤링할 뉴스 개수
            
        Returns:
            챗봇의 최종 응답 텍스트
        """
        try:
            print("뉴스 감성분석 + 챗봇 시스템 시작")
            print("=" * 60)
            
            # 1. 뉴스 크롤링 (기존 NaverNewsCrawler 사용)
            news_items = self.crawler.crawl_multiple_pages(keyword, news_count, sort=1)
            
            if not news_items:
                return f"'{keyword}' 관련 뉴스를 찾을 수 없습니다."
            
            # 2. 감성분석
            sentiment_news_items = self.sentiment_analyzer.analyze_news_list(news_items)
            
            # 3. 감성분석 결과 요약
            sentiment_result = self.chatbot.create_sentiment_summary(keyword, sentiment_news_items)
            
            # 4. 챗봇 응답 생성
            chatbot_response = self.chatbot.generate_response(sentiment_result, user_question)
            
            print("=" * 60)
            print("전체 분석 완료")
            return chatbot_response
            
        except Exception as e:
            error_msg = f"시스템 오류가 발생했습니다: {str(e)}"
            print(f"{error_msg}")
            return error_msg
    





    
    def get_sentiment_analysis_only(self, keyword: str, news_count: int = 20) -> SentimentAnalysisResult:
        """감성분석 결과만 반환 (챗봇 없이)"""
        try:
            # 뉴스 크롤링
            news_items = self.crawler.crawl_multiple_pages(keyword, news_count, sort=1)
            
            if not news_items:
                return SentimentAnalysisResult(
                    keyword=keyword,
                    total_news_count=0,
                    avg_sentiment_score=0.0,
                    positive_ratio=0.0,
                    negative_ratio=0.0,
                    neutral_ratio=0.0,
                    news_items=[],
                    analysis_summary=f"'{keyword}' 관련 뉴스를 찾을 수 없습니다."
                )
            
            # 감성분석
            sentiment_news_items = self.sentiment_analyzer.analyze_news_list(news_items)
            
            # 결과 요약
            sentiment_result = self.chatbot.create_sentiment_summary(keyword, sentiment_news_items)
            
            return sentiment_result
            
        except Exception as e:
            print(f"감성분석 오류: {e}")
            raise