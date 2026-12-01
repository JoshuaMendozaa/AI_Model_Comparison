from fastapi import WebSocket
import json

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []  
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()   
        self.active_connections.append(websocket)    
        print(f"New client connected. Total clients: {len(self.active_connections)}")   

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)    
        print(f"Client disconnected. Total clients: {len(self.active_connections)}")   

    async def broadcast(self, message: dict):
        disconnected = [] 
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except Exception as e:
                print(f"Error sending message to client: {e}")
                disconnected.append(connection)  
            
        for connection in disconnected:
            self.disconnect(connection)   


manager = ConnectionManager()   
