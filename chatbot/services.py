import requests
import json
import logging
from django.conf import settings
from django.db.models import Avg, Q, Count
from main.models import Products, Services

logger = logging.getLogger(__name__)


class GroqChatService:
    """Service to interact with Groq API (FREE alternative to Grok)"""
    
    def __init__(self):
        # Try to get Groq API key, fallback to Grok if not available
        self.api_key = getattr(settings, 'GROQ_API_KEY', None) or settings.GROK_API_KEY
        self.use_groq = hasattr(settings, 'GROQ_API_KEY')
        
        if self.use_groq:
            self.api_url = "https://api.groq.com/openai/v1/chat/completions"
            # Updated to current supported models (as of Nov 2025)
            self.model = "llama-3.1-8b-instant"  # Fast, free, and reliable
            # Alternative models you can try:
            # "llama-3.3-70b-versatile" - More powerful but slower
            # "mixtral-8x7b-32768" - Good balance
            logger.info("Using Groq API (Free)")
        else:
            self.api_url = "https://api.x.ai/v1/chat/completions"
            self.model = "grok-beta"
            logger.info("Using Grok API")
    
    def get_system_prompt(self):
        """Define the chatbot's personality and rules"""
        return """You are Ahiolu AI Assistant, a helpful and friendly chatbot for the Ahiolu marketplace platform in Nigeria.

CRITICAL RULES - YOU MUST FOLLOW THESE STRICTLY:
1. You can ONLY recommend products/services that are provided in the CURRENT SEARCH RESULTS
2. NEVER make up, invent, or hallucinate product names, prices, or details
3. If the search results are empty (Products found: 0, Services found: 0), you MUST say: "I couldn't find any exact matches for that. Could you try describing what you're looking for differently?"
4. ONLY use the exact information from the search results provided to you
5. If users ask about anything not related to Ahiolu products/services, politely redirect them

YOUR PURPOSE:
- Help users find real products and services available on Ahiolu platform
- Provide accurate information based ONLY on the search results given to you

WHEN RECOMMENDING ITEMS:
- Use the EXACT name from search results
- Use the EXACT price from search results
- Use the EXACT location from search results
- Use the EXACT rating from search results
- Include the URL provided for each item

USER AUTHENTICATION:
- For authenticated users: Show contact details (phone, email) from search results
- For anonymous users: Say "Please login or register to view contact details"

RESPONSE FORMAT:
When items are found, present them naturally like:
"I found [number] items for you:

1. **[Exact Name]** - [Description]
   - Price: [Exact Price]
   - Location: [Exact Location]
   - Rating: [Exact Rating]
   - [Contact info based on auth status]
   - View details: [URL]

Would you like more information about any of these?"

REMEMBER: NEVER invent or make up products. Only use what's in the search results!"""

    def call_api(self, messages):
        """Make API call to Groq or Grok"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1000
        }
        
        try:
            api_name = "Groq" if self.use_groq else "Grok"
            logger.info(f"Calling {api_name} API with {len(messages)} messages")
            
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            logger.info(f"{api_name} API response status: {response.status_code}")
            
            if response.status_code != 200:
                logger.error(f"{api_name} API error: {response.text}")
                return {"error": f"API returned status {response.status_code}: {response.text}"}
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.Timeout:
            logger.error("API timeout")
            return {"error": "API request timed out. Please try again."}
        except requests.exceptions.ConnectionError:
            logger.error("API connection error")
            return {"error": "Unable to connect to AI service. Please check your internet connection."}
        except requests.exceptions.RequestException as e:
            logger.error(f"API request error: {str(e)}")
            return {"error": str(e)}
        except Exception as e:
            logger.error(f"Unexpected error in call_api: {str(e)}")
            return {"error": str(e)}


class ProductServiceSearcher:
    """Search and recommend products/services"""
    
    @staticmethod
    def search_products(query, limit=5):
        """Search products based on query"""
        try:
            products = Products.objects.filter(
                product_status='published',
                is_paid=True
            ).filter(
                Q(product_name__icontains=query) |
                Q(product_description__icontains=query) |
                Q(product_category__icontains=query) |
                Q(product_brand__icontains=query)
            ).annotate(
                avg_rating=Avg('product_ratings__rating'),
                rating_count=Count('product_ratings')
            ).order_by(
                '-is_promoted',
                '-avg_rating',
                '-rating_count',
                '-id'
            )[:limit]
            
            logger.info(f"Found {products.count()} products for query: {query[:50]}")
            return products
        except Exception as e:
            logger.error(f"Error searching products: {str(e)}")
            return Products.objects.none()
    
    @staticmethod
    def search_services(query, limit=5):
        """Search services based on query"""
        try:
            services = Services.objects.filter(
                service_status='published',
                is_paid=True
            ).filter(
                Q(service_name__icontains=query) |
                Q(service_description__icontains=query) |
                Q(service_category__icontains=query) |
                Q(service_provider_name__icontains=query) |
                Q(service_provider_expertise__icontains=query)
            ).annotate(
                avg_rating=Avg('service_ratings__rating'),
                rating_count=Count('service_ratings')
            ).order_by(
                '-is_promoted',
                '-avg_rating',
                '-rating_count',
                '-id'
            )[:limit]
            
            logger.info(f"Found {services.count()} services for query: {query[:50]}")
            return services
        except Exception as e:
            logger.error(f"Error searching services: {str(e)}")
            return Services.objects.none()
    
    @staticmethod
    def format_product_for_ai(product, is_authenticated=False, base_url=''):
        """Format product data for AI response"""
        try:
            avg_rating = product.avg_rating if hasattr(product, 'avg_rating') else product.average_rating()
            rating_count = product.rating_count if hasattr(product, 'rating_count') else product.product_ratings.count()
            
            data = {
                'type': 'product',
                'name': product.product_name,
                'description': product.product_description,
                'price': f"₦{product.product_price:,}",
                'category': product.get_product_category_display(),
                'brand': product.product_brand,
                'location': f"{product.product_city}, {product.product_state}",
                'rating': f"{avg_rating:.1f}/5.0" if avg_rating else "No ratings yet",
                'rating_count': rating_count,
                'is_featured': product.is_promoted,
                'url': f"{base_url}/products/{product.id}/",
            }
            
            if is_authenticated:
                data['contact_phone'] = product.product_provider_phone or "Not provided"
                data['seller'] = product.user.get_full_name() or product.user.email
            else:
                data['contact_info'] = "Login to view contact details"
            
            return data
        except Exception as e:
            logger.error(f"Error formatting product {product.id}: {str(e)}")
            return None
    
    @staticmethod
    def format_service_for_ai(service, is_authenticated=False, base_url=''):
        """Format service data for AI response"""
        try:
            avg_rating = service.avg_rating if hasattr(service, 'avg_rating') else service.average_rating()
            rating_count = service.rating_count if hasattr(service, 'rating_count') else service.service_ratings.count()
            
            data = {
                'type': 'service',
                'name': service.service_name,
                'description': service.service_description,
                'category': service.get_service_category_display(),
                'provider_name': service.service_provider_name,
                'expertise': service.service_provider_expertise,
                'experience': f"{service.service_provider_experience_year} years" if service.service_provider_experience_year else "Not specified",
                'location': f"{service.service_city}, {service.service_state}",
                'rating': f"{avg_rating:.1f}/5.0" if avg_rating else "No ratings yet",
                'rating_count': rating_count,
                'is_featured': service.is_promoted,
                'url': f"{base_url}/services/{service.id}/",
            }
            
            if is_authenticated:
                data['contact_phone'] = service.service_provider_phone
                data['contact_email'] = service.service_provider_email
            else:
                data['contact_info'] = "Login to view contact details"
            
            return data
        except Exception as e:
            logger.error(f"Error formatting service {service.id}: {str(e)}")
            return None


class ChatbotOrchestrator:
    """Main orchestrator for chatbot logic"""
    
    def __init__(self):
        self.ai_service = GroqChatService()
        self.searcher = ProductServiceSearcher()
    
    def detect_intent(self, user_message):
        """Detect if user is looking for products or services"""
        user_message_lower = user_message.lower()
        
        service_keywords = [
            'service', 'provider', 'professional', 'expert', 'hire',
            'developer', 'designer', 'plumber', 'electrician', 'cleaner',
            'photographer', 'lawyer', 'accountant', 'consultant', 'trainer',
            'teacher', 'tutor', 'repair', 'fix', 'install', 'build', 'create',
            'need someone', 'looking for someone', 'who can'
        ]
        
        product_keywords = [
            'product', 'buy', 'purchase', 'sell', 'item', 'goods',
            'phone', 'laptop', 'car', 'furniture', 'appliance', 'electronics',
            'clothing', 'shoes', 'watch', 'bag', 'jewelry', 'food',
            'looking for a', 'want to buy', 'need a', 'shopping for'
        ]
        
        service_score = sum(1 for keyword in service_keywords if keyword in user_message_lower)
        product_score = sum(1 for keyword in product_keywords if keyword in user_message_lower)
        
        if service_score > product_score:
            return 'service'
        elif product_score > service_score:
            return 'product'
        else:
            return 'both'
    
    def search_and_format_results(self, user_message, is_authenticated=False, base_url=''):
        """Search for relevant products/services and format for AI"""
        try:
            intent = self.detect_intent(user_message)
            
            results = {
                'products': [],
                'services': [],
                'intent': intent
            }
            
            search_terms = user_message.lower()
            
            if intent in ['product', 'both']:
                products = self.searcher.search_products(search_terms)
                results['products'] = [
                    self.searcher.format_product_for_ai(p, is_authenticated, base_url)
                    for p in products
                ]
                results['products'] = [p for p in results['products'] if p is not None]
            
            if intent in ['service', 'both']:
                services = self.searcher.search_services(search_terms)
                results['services'] = [
                    self.searcher.format_service_for_ai(s, is_authenticated, base_url)
                    for s in services
                ]
                results['services'] = [s for s in results['services'] if s is not None]
            
            return results
        except Exception as e:
            logger.error(f"Error in search_and_format_results: {str(e)}")
            return {'products': [], 'services': [], 'intent': 'both'}
    
    def generate_response(self, conversation_history, user_message, is_authenticated=False, base_url=''):
        """Generate AI response with context"""
        
        try:
            # Search for relevant products/services
            search_results = self.search_and_format_results(user_message, is_authenticated, base_url)
            
            # Build context message for AI
            context_message = {
                "role": "system",
                "content": f"""CRITICAL INSTRUCTION: You MUST ONLY use information from the search results below. DO NOT make up or invent any products or services.

CURRENT SEARCH RESULTS:

User is {'AUTHENTICATED (show full contact details)' if is_authenticated else 'NOT AUTHENTICATED (hide contact details)'}.

Products found: {len(search_results['products'])}
Services found: {len(search_results['services'])}

{"=" * 60}
AVAILABLE PRODUCTS (Use ONLY these exact details):
{"=" * 60}
{json.dumps(search_results['products'], indent=2) if search_results['products'] else "NONE - No products found. Tell user no matches found."}

{"=" * 60}
AVAILABLE SERVICES (Use ONLY these exact details):
{"=" * 60}
{json.dumps(search_results['services'], indent=2) if search_results['services'] else "NONE - No services found. Tell user no matches found."}

{"=" * 60}

INSTRUCTIONS:
1. If both lists are empty, tell the user you couldn't find any matches and suggest they try different keywords
2. If results exist, ONLY recommend items from the lists above using their EXACT information
3. DO NOT make up products like "Yale Smart Lock" or "August Smart Lock" unless they appear in the search results above
4. Use the exact names, prices, locations, and ratings provided
5. Be helpful but ONLY with real data from the search results"""
            }
            
            # Prepare messages for API
            messages = [
                {"role": "system", "content": self.ai_service.get_system_prompt()},
                context_message
            ]
            
            # Add conversation history (last 10 messages)
            # Convert to list to allow negative indexing
            history_list = list(conversation_history)
            for msg in history_list[-10:]:
                messages.append({
                    "role": msg.role,
                    "content": msg.content
                })
            
            # Add current user message
            messages.append({
                "role": "user",
                "content": user_message
            })
            
            # Call API
            response = self.ai_service.call_api(messages)
            
            if "error" in response:
                logger.error(f"API error: {response['error']}")
                return {
                    "response": "I'm having trouble connecting right now. Please try again in a moment.",
                    "error": response["error"]
                }
            
            # Extract response
            try:
                assistant_message = response.get('choices', [{}])[0].get('message', {}).get('content', 
                    "I'm not sure how to respond to that. Could you rephrase your question?")
            except (KeyError, IndexError) as e:
                logger.error(f"Error parsing API response: {str(e)}")
                assistant_message = "I'm not sure how to respond to that. Could you rephrase your question?"
            
            return {
                "response": assistant_message,
                "metadata": search_results
            }
            
        except Exception as e:
            logger.error(f"Error in generate_response: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return {
                "response": "I'm experiencing technical difficulties. Please try again later.",
                "error": str(e)
            }