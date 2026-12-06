"""Multi-tenant Merchant Admin AI Suite: 1-Photo Listing, Paste-to-Order, Landing Copy, Risk, Recovery, Brief, Reply & Copilot."""

import asyncio
import base64
import io
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from app.services.bg_remover import BackgroundMode, clean_product_image


# ---------------------------------------------------------------------------
# 1. One-Photo Auto Product Listing Schemas & Generator
# ---------------------------------------------------------------------------
class ProductSpecItem(BaseModel):
    name: str = Field(max_length=80, description="Specification label, e.g. 'ফ্যাব্রিক (Fabric)' or 'কালার (Color)'")
    value: str = Field(max_length=160, description="Specification value in Bangla/English")


class ProductSeoData(BaseModel):
    meta_title: str = Field(max_length=120)
    meta_description: str = Field(max_length=260)
    keywords: list[str] = Field(default_factory=list, max_length=12)
    tags: list[str] = Field(default_factory=list, max_length=10)


class LlmPhotoListing(BaseModel):
    title_bn: str = Field(max_length=160, description="Attractive Bangladeshi e-commerce product title in Bangla")
    title_en: str = Field(max_length=160, description="Clean professional English product title")
    slug: str = Field(max_length=120, description="Lowercase hyphenated ASCII URL slug based on title_en")
    short_description_bn: str = Field(max_length=320)
    description_bn: str = Field(max_length=2500, description="Well-structured Bangla product description with bullet points (•)")
    description_en: str = Field(max_length=2000, description="Concise English product description with bullet points")
    matched_category: str = Field(default="", max_length=120, description="Exact category name from provided list if one fits, else best suggested category")
    detected_brand: str = Field(default="", max_length=80, description="Brand name only if clearly visible on product/tag, else empty")
    urgency_message_bn: str = Field(default="সীমিত স্টক — স্টক শেষ হওয়ার আগেই অর্ডার করুন!", max_length=140)
    specifications: list[ProductSpecItem] = Field(default_factory=list, max_length=8)
    seo: ProductSeoData


def _prepare_vision_jpeg_b64(raw_bytes: bytes) -> str:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw_bytes))).convert("RGB")
    img.thumbnail((960, 960), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode("ascii")


async def generate_product_from_photo(
    llm: Any,
    raw_image_bytes: bytes,
    *,
    background_mode: BackgroundMode = "studio_white",
    categories: list[str] | None = None,
    hint: str | None = None,
    store_name: str = "",
) -> dict[str, Any]:
    vision_b64 = await asyncio.to_thread(_prepare_vision_jpeg_b64, raw_image_bytes)
    cats_text = ", ".join(c.strip() for c in (categories or [])[:60] if c.strip()) or "(none provided)"
    hint_text = (hint or "").strip()[:400]

    sys_msg = SystemMessage(
        "You are an expert Bangladeshi e-commerce catalog merchandiser and SEO copywriter. "
        "Analyze the uploaded product photo carefully (product type, material/texture, colour, pattern, visible brand label, use case). "
        "Write persuasive, honest, conversion-ready Bangla (বাংলাদেশি প্রমিত বাংলা) and English product copy. "
        "Never invent fake warranties or certifications not supported by the product type or merchant hint. "
        "If a category from the store's category list fits, set matched_category to that EXACT string."
    )
    user_prompt = (
        f"Store name: {store_name or 'Online Store'}\n"
        f"Available store categories: {cats_text}\n"
        f"Merchant optional note: {hint_text or '(none)'}\n\n"
        "Generate complete bilingual product listing metadata, specifications, and SEO tags from this photo."
    )
    human_msg = HumanMessage(
        content=[
            {"type": "text", "text": user_prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{vision_b64}"}},
        ]
    )

    bg_task = asyncio.create_task(clean_product_image(raw_image_bytes, background_mode))
    llm_task = asyncio.create_task(llm.with_structured_output(LlmPhotoListing).ainvoke([sys_msg, human_msg]))
    cleaned_img, parsed = await asyncio.gather(bg_task, llm_task)
    listing = parsed if isinstance(parsed, LlmPhotoListing) else LlmPhotoListing.model_validate(parsed)

    data = listing.model_dump()
    data["title_bilingual"] = f"{listing.title_bn} | {listing.title_en}"
    data["cleaned_image"] = cleaned_img
    return data


# ---------------------------------------------------------------------------
# 2. Paste Customer Message -> 1-Click Auto Order Parser
# ---------------------------------------------------------------------------
class ParsedOrderItem(BaseModel):
    product_id: str = Field(default="", description="Exact id from store catalog if matched, else empty")
    product_name: str = Field(max_length=160)
    quantity: int = Field(default=1, ge=1, le=500)
    variant: str = Field(default="", max_length=100, description="Detected colour/size/weight if mentioned")


class ParsedOrderOut(BaseModel):
    customer_name: str = Field(default="", max_length=120)
    customer_phone: str = Field(default="", max_length=20, description="Normalized 11-digit BD mobile starting with 01, digits only")
    alt_phone: str = Field(default="", max_length=20)
    shipping_address: str = Field(default="", max_length=400)
    delivery_area: Literal["inside_dhaka", "outside_dhaka"] = "outside_dhaka"
    items: list[ParsedOrderItem] = Field(default_factory=list, max_length=15)
    order_note: str = Field(default="", max_length=300)
    confidence_note_bn: str = Field(default="", max_length=200)


async def parse_order_message(
    llm: Any,
    raw_text: str,
    catalog: list[dict[str, Any]] | None = None,
) -> ParsedOrderOut:
    cat_lines = "\n".join(
        f"- id={str(p.get('id',''))[:60]} | name={str(p.get('name',''))[:100]} | price={p.get('price','')}"
        for p in (catalog or [])[:120]
    ) or "(no catalog provided)"

    sys_msg = SystemMessage(
        "You extract structured Bangladeshi e-commerce Cash-on-Delivery order fields from messy Facebook Inbox, WhatsApp, or phone notes (Bangla, Banglish, or English). "
        "Rules:\n"
        "1. Convert Bengali digits (০১২৩৪৫৬৭৮৯) in phone numbers and quantities to ASCII digits (0123456789).\n"
        "2. Strip +88 or 88 from Bangladesh phone numbers so 01XXXXXXXXX is 11 digits.\n"
        "3. Set delivery_area='inside_dhaka' ONLY for Dhaka metropolitan areas (Mirpur, Uttara, Dhanmondi, Mohammadpur, Gulshan, Banani, Badda, Rampura, Jatrabari, Motijheel, Old Dhaka, etc.); suburbs/districts outside Dhaka city = 'outside_dhaka'.\n"
        "4. Match mentioned products to the closest item in the store catalog and copy its exact product_id."
    )
    human_msg = HumanMessage(
        f"Store Catalog:\n{cat_lines}\n\nCustomer Message:\n<<<\n{raw_text[:3000]}\n>>>"
    )
    raw = await llm.with_structured_output(ParsedOrderOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, ParsedOrderOut) else ParsedOrderOut.model_validate(raw)


# ---------------------------------------------------------------------------
# 3. 1-Click Landing Page & Facebook Boost Ad Copy Generator
# ---------------------------------------------------------------------------
class LandingFaqItem(BaseModel):
    question: str = Field(max_length=180)
    answer: str = Field(max_length=450)


class FacebookAdCopyItem(BaseModel):
    angle: str = Field(max_length=60, description="e.g. 'সমস্যা ও সমাধান হুক', 'অফার ও আর্জেন্সি', 'রিভিউ/ট্রাস্ট অ্যাঙ্গেল'")
    headline: str = Field(max_length=100)
    primary_text: str = Field(max_length=900)


class LandingCopyOut(BaseModel):
    title: str = Field(max_length=160)
    headline: str = Field(max_length=180)
    subheadline: str = Field(max_length=400)
    offer_badge: str = Field(max_length=90)
    bullet_points: list[str] = Field(min_length=4, max_length=5)
    trust_box_1_title: str = Field(max_length=90)
    trust_box_1_desc: str = Field(max_length=220)
    trust_box_2_title: str = Field(max_length=90)
    trust_box_2_desc: str = Field(max_length=220)
    faqs: list[LandingFaqItem] = Field(min_length=4, max_length=5)
    fb_ads: list[FacebookAdCopyItem] = Field(min_length=3, max_length=3)


async def generate_landing_copy(llm: Any, payload: dict[str, Any]) -> LandingCopyOut:
    sys_msg = SystemMessage(
        "You are Bangladesh's top direct-response e-commerce landing page and Facebook Ads copywriter. "
        "Write high-converting, trustworthy, natural Bangladeshi Bangla copy tailored to the given product. "
        "Emphasize Cash on Delivery (পণ্য হাতে পেয়ে দেখে মূল্য পরিশোধ) and genuine benefits."
    )
    human_msg = HumanMessage(
        f"Product Name: {str(payload.get('product_name',''))[:200]}\n"
        f"Sale Price: ৳{payload.get('price','')}\n"
        f"Regular Price: ৳{payload.get('original_price','')}\n"
        f"Category: {str(payload.get('category',''))[:100]}\n"
        f"Product Details: {str(payload.get('description',''))[:1500]}\n"
        f"Free Delivery: {bool(payload.get('free_delivery', False))}"
    )
    raw = await llm.with_structured_output(LandingCopyOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, LandingCopyOut) else LandingCopyOut.model_validate(raw)


# ---------------------------------------------------------------------------
# 4. COD Fake Order & Return Risk Shield
# ---------------------------------------------------------------------------
class OrderRiskOut(BaseModel):
    risk_level: Literal["low", "medium", "high"]
    risk_score: int = Field(ge=0, le=100)
    badge_bn: str = Field(max_length=60)
    reasons_bn: list[str] = Field(default_factory=list, max_length=4)
    moderator_action_bn: str = Field(max_length=240)
    whatsapp_confirm_text: str = Field(max_length=500)


async def analyze_order_risk(llm: Any, payload: dict[str, Any]) -> OrderRiskOut:
    sys_msg = SystemMessage(
        "You evaluate Cash-on-Delivery (COD) e-commerce order return/fraud risk in Bangladesh. "
        "Check address completeness (house/road/area/thana/district vs vague 1-word address), phone validity, order value, and past delivery/cancel counts. "
        "Give practical Bangla guidance for the order confirmation moderator and a polite WhatsApp confirmation message."
    )
    human_msg = HumanMessage(f"Order Data:\n{str(payload)[:2000]}")
    raw = await llm.with_structured_output(OrderRiskOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, OrderRiskOut) else OrderRiskOut.model_validate(raw)


# ---------------------------------------------------------------------------
# 5. Abandoned / Incomplete Checkout Recovery Pitch
# ---------------------------------------------------------------------------
class RecoveryPitchOut(BaseModel):
    whatsapp_message: str = Field(max_length=700)
    sms_message: str = Field(max_length=160)
    call_script_bn: str = Field(max_length=350)


async def generate_recovery_pitch(llm: Any, payload: dict[str, Any]) -> RecoveryPitchOut:
    sys_msg = SystemMessage(
        "You write warm, helpful, non-pushy Bangladeshi Bangla abandoned-checkout recovery messages for WhatsApp, concise SMS, and a 2-sentence phone script."
    )
    human_msg = HumanMessage(
        f"Store: {payload.get('store_name','আমাদের শপ')}\n"
        f"Customer: {payload.get('customer_name','স্যার/ম্যাম')}\n"
        f"Items: {payload.get('items_summary','প্রোডাক্ট')}\n"
        f"Total: ৳{payload.get('total','')}\n"
        f"Drop-off Stage: {payload.get('drop_off_stage','')}"
    )
    raw = await llm.with_structured_output(RecoveryPitchOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, RecoveryPitchOut) else RecoveryPitchOut.model_validate(raw)


# ---------------------------------------------------------------------------
# 6. Daily AI Business Briefing
# ---------------------------------------------------------------------------
class BusinessBriefOut(BaseModel):
    headline_bn: str = Field(max_length=160)
    highlights_bn: list[str] = Field(min_length=3, max_length=4)
    priority_actions_bn: list[str] = Field(min_length=2, max_length=3)


async def generate_business_brief(llm: Any, payload: dict[str, Any]) -> BusinessBriefOut:
    sys_msg = SystemMessage(
        "You are an executive e-commerce business advisor for a Bangladeshi store owner. "
        "Summarize today's store health in crisp, motivating, actionable Bangla based strictly on the provided metrics."
    )
    human_msg = HumanMessage(f"Live Store Metrics:\n{str(payload)[:2500]}")
    raw = await llm.with_structured_output(BusinessBriefOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, BusinessBriefOut) else BusinessBriefOut.model_validate(raw)


# ---------------------------------------------------------------------------
# 7. Smart Review Reply & Campaign Copy
# ---------------------------------------------------------------------------
class ReviewReplyOut(BaseModel):
    reply_bn: str = Field(max_length=500)


async def generate_review_reply(llm: Any, payload: dict[str, Any]) -> ReviewReplyOut:
    sys_msg = SystemMessage(
        "Write a polite, authentic, warm Bangladeshi Bangla store owner reply to a customer product review. "
        "If rating >= 4, thank them warmly; if rating <= 3, apologize empathetically and offer quick support."
    )
    human_msg = HumanMessage(
        f"Store: {payload.get('store_name','')}\n"
        f"Customer: {payload.get('customer_name','')}\n"
        f"Product: {payload.get('product_name','')}\n"
        f"Rating: {payload.get('rating', 5)}/5\n"
        f"Review: {str(payload.get('review_text',''))[:800]}"
    )
    raw = await llm.with_structured_output(ReviewReplyOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, ReviewReplyOut) else ReviewReplyOut.model_validate(raw)


# ---------------------------------------------------------------------------
# 8. Admin Store Manager Copilot Chat
# ---------------------------------------------------------------------------
class CopilotReplyOut(BaseModel):
    answer_bn: str = Field(max_length=2000)
    suggested_followups: list[str] = Field(default_factory=list, max_length=3)


async def ask_admin_copilot(llm: Any, payload: dict[str, Any]) -> CopilotReplyOut:
    sys_msg = SystemMessage(
        "You are 'HaqPlus AI স্টোর ম্যানেজার', a smart assistant inside the store owner's admin dashboard. "
        "Answer questions using the provided live store snapshot, or write marketing copy (SMS, Facebook posts, offer popups, coupon ideas) in natural Bangladeshi Bangla."
    )
    human_msg = HumanMessage(
        f"Store Snapshot:\n{str(payload.get('snapshot', {}))[:3000]}\n\n"
        f"Admin Question:\n{str(payload.get('question', ''))[:1000]}"
    )
    raw = await llm.with_structured_output(CopilotReplyOut).ainvoke([sys_msg, human_msg])
    return raw if isinstance(raw, CopilotReplyOut) else CopilotReplyOut.model_validate(raw)
