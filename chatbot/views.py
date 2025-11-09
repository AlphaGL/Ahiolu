from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.sessions.models import Session
import json
import uuid
import traceback
import logging

from .models import ChatSession, ChatMessage
from .services import ChatbotOrchestrator

# Set up logging
logger = logging.getLogger(__name__)


def get_or_create_session(request):
    """Get or create chat session"""
    
    try:
        # For authenticated users
        if request.user.is_authenticated:
            session, created = ChatSession.objects.get_or_create(
                user=request.user,
                is_active=True,
                defaults={'session_id': str(uuid.uuid4())}
            )
            return session
        
        # For anonymous users, use Django session
        session_id = request.session.get('chat_session_id')
        
        if session_id:
            try:
                session = ChatSession.objects.get(session_id=session_id, is_active=True)
                return session
            except ChatSession.DoesNotExist:
                pass
        
        # Create new session for anonymous user
        session_id = str(uuid.uuid4())
        session = ChatSession.objects.create(session_id=session_id)
        request.session['chat_session_id'] = session_id
        
        return session
    except Exception as e:
        logger.error(f"Error in get_or_create_session: {str(e)}")
        logger.error(traceback.format_exc())
        raise


@require_http_methods(["GET"])
def chatbot_page(request):
    """Render the chatbot page"""
    return render(request, 'chatbot/chat.html')


@csrf_exempt
@require_http_methods(["POST"])
def chat_api(request):
    """Handle chat messages"""
    
    try:
        # Parse request body
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {str(e)}")
            return JsonResponse({
                'error': 'Invalid JSON format'
            }, status=400)
        
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return JsonResponse({
                'error': 'Message cannot be empty'
            }, status=400)
        
        # Get or create session
        try:
            session = get_or_create_session(request)
            logger.info(f"Session created/retrieved: {session.session_id}")
        except Exception as e:
            logger.error(f"Session creation failed: {str(e)}")
            logger.error(traceback.format_exc())
            return JsonResponse({
                'error': f'Session error: {str(e)}'
            }, status=500)
        
        # Save user message
        try:
            user_msg = ChatMessage.objects.create(
                session=session,
                role='user',
                content=user_message
            )
            logger.info(f"User message saved: {user_msg.id}")
        except Exception as e:
            logger.error(f"Failed to save user message: {str(e)}")
            logger.error(traceback.format_exc())
            return JsonResponse({
                'error': f'Database error: {str(e)}'
            }, status=500)
        
        # Get conversation history
        try:
            # Order by timestamp and limit to last 50 messages
            conversation_history = list(
                session.messages.all().order_by('timestamp')[:50]
            )
            logger.info(f"Retrieved {len(conversation_history)} messages from history")
        except Exception as e:
            logger.error(f"Failed to get conversation history: {str(e)}")
            conversation_history = []
        
        # Generate response
        try:
            orchestrator = ChatbotOrchestrator()
            base_url = request.build_absolute_uri('/').rstrip('/')
            
            logger.info(f"Generating response for: {user_message[:50]}...")
            
            result = orchestrator.generate_response(
                conversation_history=conversation_history,
                user_message=user_message,
                is_authenticated=request.user.is_authenticated,
                base_url=base_url
            )
            
            logger.info(f"Response generated successfully")
            
        except Exception as e:
            logger.error(f"Orchestrator error: {str(e)}")
            logger.error(traceback.format_exc())
            
            # Return a user-friendly error
            result = {
                'response': "I'm having trouble processing your request right now. Please try again in a moment.",
                'error': str(e)
            }
        
        # Save assistant response
        try:
            assistant_msg = ChatMessage.objects.create(
                session=session,
                role='assistant',
                content=result['response'],
                metadata=result.get('metadata')
            )
            logger.info(f"Assistant message saved: {assistant_msg.id}")
        except Exception as e:
            logger.error(f"Failed to save assistant message: {str(e)}")
            logger.error(traceback.format_exc())
            # Still return the response even if we can't save it
        
        return JsonResponse({
            'response': result['response'],
            'session_id': session.session_id,
            'is_authenticated': request.user.is_authenticated
        })
        
    except Exception as e:
        logger.error(f"Unexpected error in chat_api: {str(e)}")
        logger.error(traceback.format_exc())
        return JsonResponse({
            'error': f'An unexpected error occurred: {str(e)}'
        }, status=500)


@require_http_methods(["GET"])
def get_chat_history(request):
    """Get chat history for current session"""
    
    try:
        session = get_or_create_session(request)
        messages = session.messages.all().order_by('timestamp')[:100]
        
        history = [
            {
                'role': msg.role,
                'content': msg.content,
                'timestamp': msg.timestamp.isoformat()
            }
            for msg in messages
        ]
        
        return JsonResponse({
            'history': history,
            'session_id': session.session_id
        })
        
    except Exception as e:
        logger.error(f"Error getting chat history: {str(e)}")
        logger.error(traceback.format_exc())
        return JsonResponse({
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def clear_chat_history(request):
    """Clear chat history"""
    
    try:
        session = get_or_create_session(request)
        
        # Mark session as inactive
        session.is_active = False
        session.save()
        
        # Clear session ID for anonymous users
        if not request.user.is_authenticated:
            request.session.pop('chat_session_id', None)
        
        return JsonResponse({
            'message': 'Chat history cleared successfully'
        })
        
    except Exception as e:
        logger.error(f"Error clearing chat history: {str(e)}")
        logger.error(traceback.format_exc())
        return JsonResponse({
            'error': str(e)
        }, status=500)