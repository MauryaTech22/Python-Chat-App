# chat_server.py
import socket
import threading
import datetime
import time

class ChatServer:
    def __init__(self, host='localhost', port=12345):
        self.host = host
        self.port = port
        self.clients = {}
        self.nicknames = {}
        self.muted_users = set()
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
    def start_server(self):
        """Start the chat server"""
        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen()
            print(f"Server started on {self.host}:{self.port}")
            self.log_event("SERVER", f"Server started on {self.host}:{self.port}")
            
            # Accept connections in a separate thread
            accept_thread = threading.Thread(target=self.accept_connections)
            accept_thread.daemon = True
            accept_thread.start()
            
            # Keep the main thread alive
            while True:
                time.sleep(1)
                
        except Exception as e:
            print(f"Error starting server: {e}")
        finally:
            self.server_socket.close()
    
    def accept_connections(self):
        """Accept incoming client connections"""
        while True:
            try:
                client_socket, address = self.server_socket.accept()
                print(f"Connection from {address}")
                
                # Start a new thread for the client
                client_thread = threading.Thread(target=self.handle_client, args=(client_socket,))
                client_thread.daemon = True
                client_thread.start()
                
            except Exception as e:
                print(f"Error accepting connection: {e}")
                break
    
    def handle_client(self, client_socket):
        """Handle communication with a client"""
        nickname = None
        try:
            # Request and validate nickname
            client_socket.send("NICK".encode('utf-8'))
            nickname = client_socket.recv(1024).decode('utf-8')
            
            if nickname in self.nicknames.values():
                client_socket.send("REJECTED".encode('utf-8'))
                client_socket.close()
                return
            else:
                client_socket.send("ACCEPTED".encode('utf-8'))
            
            # Store client information
            self.clients[client_socket] = nickname
            self.nicknames[client_socket] = nickname
            
            # Broadcast user join
            self.broadcast_message(f"{nickname} joined the chat!", "SERVER")
            self.log_event(nickname, "joined the chat")
            print(f"{nickname} joined the chat")
            
            # Send welcome message
            welcome_msg = f"Welcome to the chat, {nickname}! Type /help for commands."
            client_socket.send(welcome_msg.encode('utf-8'))
            
            # Handle messages from client
            while True:
                message = client_socket.recv(1024).decode('utf-8')
                if not message:
                    break
                    
                # Check for commands
                if message.startswith('/'):
                    self.handle_command(client_socket, message)
                else:
                    # Broadcast regular message
                    self.broadcast_message(message, nickname)
                    
        except Exception as e:
            print(f"Error handling client: {e}")
        finally:
            # Clean up on disconnect
            if client_socket in self.clients:
                nickname = self.clients[client_socket]
                del self.clients[client_socket]
                del self.nicknames[client_socket]
                
                if nickname in self.muted_users:
                    self.muted_users.remove(nickname)
                    
                self.broadcast_message(f"{nickname} left the chat.", "SERVER")
                self.log_event(nickname, "left the chat")
                print(f"{nickname} left the chat")
                client_socket.close()
    
    def handle_command(self, client_socket, command):
        """Handle client commands"""
        nickname = self.nicknames[client_socket]
        parts = command.split(' ')
        cmd = parts[0].lower()
        
        if cmd == '/exit':
            client_socket.send("EXIT".encode('utf-8'))
            
        elif cmd == '/mute' and len(parts) > 1:
            target_nickname = parts[1]
            if target_nickname in self.nicknames.values():
                self.muted_users.add(target_nickname)
                client_socket.send(f"Muted {target_nickname}".encode('utf-8'))
                self.log_event("SERVER", f"{nickname} muted {target_nickname}")
            else:
                client_socket.send(f"User {target_nickname} not found.".encode('utf-8'))
                
        elif cmd == '/unmute' and len(parts) > 1:
            target_nickname = parts[1]
            if target_nickname in self.muted_users:
                self.muted_users.remove(target_nickname)
                client_socket.send(f"Unmuted {target_nickname}".encode('utf-8'))
                self.log_event("SERVER", f"{nickname} unmuted {target_nickname}")
            else:
                client_socket.send(f"User {target_nickname} is not muted.".encode('utf-8'))
                
        elif cmd == '/help':
            help_msg = "Commands: /exit, /mute [user], /unmute [user], /help"
            client_socket.send(help_msg.encode('utf-8'))
            
        else:
            client_socket.send("Unknown command. Type /help for available commands.".encode('utf-8'))
    
    def broadcast_message(self, message, sender):
        """Send a message to all connected clients"""
        if sender in self.muted_users:
            return
            
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {sender}: {message}"
        
        for client in self.clients:
            try:
                client.send(formatted_message.encode('utf-8'))
            except:
                # Remove faulty client
                self.remove_client(client)
                
        # Log the message
        self.log_event(sender, message)
    
    def remove_client(self, client_socket):
        """Remove a client from the server"""
        if client_socket in self.clients:
            nickname = self.clients[client_socket]
            del self.clients[client_socket]
            del self.nicknames[client_socket]
            
            if nickname in self.muted_users:
                self.muted_users.remove(nickname)
                
            self.broadcast_message(f"{nickname} has been disconnected.", "SERVER")
            self.log_event(nickname, "disconnected unexpectedly")
            client_socket.close()
    
    def log_event(self, sender, message):
        """Save chat logs to file"""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {sender}: {message}\n"
        
        with open("chat_logs.txt", "a") as log_file:
            log_file.write(log_entry)

if __name__ == "__main__":
    server = ChatServer()
    server.start_server()