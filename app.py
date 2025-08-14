from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit, disconnect
import json
import uuid
from datetime import datetime
from flask_cors import CORS


app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'your-secret-key-here'
socketio = SocketIO(app, cors_allowed_origins="*")

# Store connected clients and their data
connected_clients = {}
message_history = []

@app.route('/')
def index():
    """Home page with connection status"""
    return jsonify({
        'status': 'WebSocket Server Running',
        'connected_clients': len(connected_clients),
        'total_messages': len(message_history)
    })

@app.route('/api/connect', methods=['POST'])
def api_connect():
    """API endpoint to initiate WebSocket connection"""
    try:
        data = request.get_json()
        client_id = data.get('client_id', str(uuid.uuid4()))
        client_name = data.get('client_name', f'Client-{client_id[:8]}')
        
        # Check if client is already connected
        if client_id in connected_clients:
            return jsonify({
                'status': 'error',
                'message': 'Client already connected',
                'client_id': client_id
            }), 400
        
        # Store client info
        connected_clients[client_id] = {
            'id': client_id,
            'name': client_name,
            'connected_at': datetime.now().isoformat(),
            'last_seen': datetime.now().isoformat()
        }
        
        # Broadcast new client connection
        socketio.emit('client_connected', {
            'client_id': client_id,
            'client_name': client_name,
            'timestamp': datetime.now().isoformat()
        })
        
        return jsonify({
            'status': 'success',
            'message': 'Connection initiated successfully',
            'client_id': client_id,
            'client_name': client_name,
            'websocket_url': 'ws://localhost:5000/socket.io/'
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/api/disconnect', methods=['POST'])
def api_disconnect():
    """API endpoint to disconnect a client"""
    try:
        data = request.get_json()
        client_id = data.get('client_id')
        
        if not client_id:
            return jsonify({
                'status': 'error',
                'message': 'client_id is required'
            }), 400
        
        if client_id not in connected_clients:
            return jsonify({
                'status': 'error',
                'message': 'Client not found'
            }), 404
        
        # Remove client from connected list
        client_info = connected_clients.pop(client_id)
        
        # Broadcast client disconnection
        socketio.emit('client_disconnected', {
            'client_id': client_id,
            'client_name': client_info['name'],
            'timestamp': datetime.now().isoformat()
        })
        
        return jsonify({
            'status': 'success',
            'message': 'Client disconnected successfully',
            'client_id': client_id
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/api/send', methods=['POST'])
def api_send_message():
    """API endpoint to send a message to all connected clients"""
    try:
        data = request.get_json()
        message = data.get('message')
        sender_id = data.get('sender_id', 'api')
        sender_name = data.get('sender_name', 'API')
        
        if not message:
            return jsonify({
                'status': 'error',
                'message': 'message is required'
            }), 400
        
        # Create message object
        message_obj = {
            'id': str(uuid.uuid4()),
            'message': message,
            'sender_id': sender_id,
            'sender_name': sender_name,
            'timestamp': datetime.now().isoformat(),
            'type': 'api_message'
        }
        
        # Store in history
        message_history.append(message_obj)
        
        # Broadcast to all connected clients
        socketio.emit('new_message', message_obj)
        
        return jsonify({
            'status': 'success',
            'message': 'Message sent successfully',
            'message_id': message_obj['id']
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/api/messages', methods=['GET'])
def api_get_messages():
    """API endpoint to get message history"""
    try:
        limit = request.args.get('limit', 50, type=int)
        messages = message_history[-limit:] if len(message_history) > limit else message_history
        
        return jsonify({
            'status': 'success',
            'messages': messages,
            'total': len(message_history),
            'returned': len(messages)
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

@app.route('/api/clients', methods=['GET'])
def api_get_clients():
    """API endpoint to get connected clients"""
    try:
        return jsonify({
            'status': 'success',
            'clients': list(connected_clients.values()),
            'total': len(connected_clients)
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

# WebSocket event handlers
@socketio.on('connect')
def handle_connect():
    """Handle WebSocket connection"""
    client_id = request.sid
    print(f'Client connected: {client_id}')
    
    # Send welcome message
    emit('welcome', {
        'message': 'Connected to WebSocket server',
        'client_id': client_id,
        'timestamp': datetime.now().isoformat()
    })

@socketio.on('disconnect')
def handle_disconnect():
    """Handle WebSocket disconnection"""
    client_id = request.sid
    print(f'Client disconnected: {client_id}')
    
    # Remove from connected clients if exists
    for cid, client_info in list(connected_clients.items()):
        if client_info.get('socket_id') == client_id:
            connected_clients.pop(cid)
            break

@socketio.on('join')
def handle_join(data):
    """Handle client joining with identification"""
    try:
        client_id = data.get('client_id')
        client_name = data.get('client_name', f'Client-{client_id[:8]}')
        
        if client_id in connected_clients:
            connected_clients[client_id]['socket_id'] = request.sid
            connected_clients[client_id]['last_seen'] = datetime.now().isoformat()
            
            emit('joined', {
                'status': 'success',
                'client_id': client_id,
                'client_name': client_name,
                'timestamp': datetime.now().isoformat()
            })
        else:
            emit('joined', {
                'status': 'error',
                'message': 'Client not registered. Use /api/connect first.'
            })
            
    except Exception as e:
        emit('joined', {
            'status': 'error',
            'message': str(e)
        })

@socketio.on('send_message')
def handle_message(data):
    """Handle incoming messages from WebSocket clients"""
    try:
        message = data.get('message')
        sender_id = data.get('sender_id')
        sender_name = data.get('sender_name', f'Client-{sender_id[:8]}')
        
        if not message or not sender_id:
            emit('error', {'message': 'message and sender_id are required'})
            return
        
        # Create message object
        message_obj = {
            'id': str(uuid.uuid4()),
            'message': message,
            'sender_id': sender_id,
            'sender_name': sender_name,
            'timestamp': datetime.now().isoformat(),
            'type': 'websocket_message'
        }
        
        # Store in history
        message_history.append(message_obj)
        
        # Broadcast to all clients
        socketio.emit('new_message', message_obj)
        
        # Confirm message received
        emit('message_sent', {
            'status': 'success',
            'message_id': message_obj['id']
        })
        
    except Exception as e:
        emit('error', {'message': str(e)})

@socketio.on('get_history')
def handle_get_history(data):
    """Handle request for message history"""
    try:
        limit = data.get('limit', 50)
        messages = message_history[-limit:] if len(message_history) > limit else message_history
        
        emit('message_history', {
            'messages': messages,
            'total': len(message_history),
            'returned': len(messages)
        })
        
    except Exception as e:
        emit('error', {'message': str(e)})

if __name__ == '__main__':
    print("Starting Flask WebSocket Server...")
    print("API Endpoints:")
    print("  GET  / - Server status")
    print("  POST /api/connect - Connect a client")
    print("  POST /api/disconnect - Disconnect a client")
    print("  POST /api/send - Send a message")
    print("  GET  /api/messages - Get message history")
    print("  GET  /api/clients - Get connected clients")
    print("\nWebSocket Events:")
    print("  connect - Client connects")
    print("  join - Client joins with ID")
    print("  send_message - Send a message")
    print("  get_history - Get message history")
    print("  disconnect - Client disconnects")
    
    socketio.run(app, host='0.0.0.0', port=6000, debug=True)
