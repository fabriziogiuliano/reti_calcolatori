from flask import Flask, request, jsonify

# A minimal web application: it runs on h1 and answers the HTTP requests of the
# other hosts. Each function below answers one URL (a "route").
app = Flask(__name__)

messages = []    # kept in memory: lost when the server stops


# GET /  ->  plain text
@app.route('/')
def index():
    return 'Hello from the Flask server on h1\n'


# GET /hello/<name>  ->  a part of the URL becomes a parameter;
# request.remote_addr is the IP address of the client that sent the request
@app.route('/hello/<name>')
def hello(name):
    return 'Hello %s, your IP address is %s\n' % (name, request.remote_addr)


# GET /messages  ->  the list of messages, as JSON
@app.route('/messages', methods=['GET'])
def get_messages():
    return jsonify(messages)


# POST /messages  ->  the client sends a message as JSON; the answer is 201 Created
@app.route('/messages', methods=['POST'])
def add_message():
    msg = request.get_json()
    msg['from'] = request.remote_addr
    messages.append(msg)
    return jsonify(msg), 201


if __name__ == '__main__':
    # 0.0.0.0: listen on all the interfaces of the host, port 5000
    app.run(host='0.0.0.0', port=5000)
