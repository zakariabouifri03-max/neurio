"""Deterministic, self-authored training corpus for NEXORA Mini (v2).

No pretrained model and no external dataset is used: every example is produced
from templates, factual rules and multilingual (English / Darija / Arabic)
conversation patterns written in this file.
"""

from __future__ import annotations

import random
from typing import Iterator

USER = "<user>"
ASSISTANT = "<assistant>"
END = "<end>"

CONCEPTS: list[tuple[str, str]] = [
    ("hash table", "A hash table maps keys to values using a hash function that computes an array index. It allows fast average-case lookup, insertion and deletion."),
    ("neural network", "A neural network is a machine learning model made of layers of connected numerical units. It learns patterns by adjusting weights to reduce prediction error."),
    ("transformer attention", "Attention lets each token weigh other tokens in a sequence to gather relevant context. Transformer blocks combine attention with feed-forward layers."),
    ("recursion", "Recursion is when a function calls itself on a smaller input until it reaches a base case. It is useful for trees, sorting and divide-and-conquer algorithms."),
    ("binary search", "Binary search finds a target in a sorted array by repeatedly comparing with the middle element. It discards half of the remaining range each step, running in logarithmic time."),
    ("API", "An API is a defined interface that lets one program request data or behavior from another. It specifies endpoints, inputs, outputs and error formats."),
    ("database", "A database stores structured information so applications can query and update it reliably. Relational databases organize data into tables with keys and relationships."),
    ("HTTP", "HTTP is the request-response protocol used by web clients and servers. A request carries a method and URL, and the server replies with a status code and body."),
    ("encryption", "Encryption transforms readable data into ciphertext using a key so unauthorized readers cannot understand it. Decryption reverses the process with the right key."),
    ("quantization", "Quantization stores model weights with fewer bits, such as 4-bit integers instead of 32-bit floats. It reduces memory and speeds up inference on limited hardware."),
    ("gradient descent", "Gradient descent updates model parameters in the direction that reduces a loss function. The gradient tells how much each parameter contributes to the error."),
    ("overfitting", "Overfitting happens when a model memorizes training examples instead of learning general patterns. Regularization, more data and early stopping help prevent it."),
    ("linked list", "A linked list is a sequence of nodes where each node points to the next. Insertion is cheap when the position is known, but random access is slow."),
    ("stack", "A stack is a last-in first-out data structure supporting push and pop. It is used for expression evaluation, undo history and function call frames."),
    ("queue", "A queue is a first-in first-out data structure supporting enqueue and dequeue. It is used for scheduling tasks and breadth-first search."),
    ("compiler", "A compiler translates source code into machine code or another target language. It typically parses the source, checks semantics and optimizes before code generation."),
    ("operating system", "An operating system manages hardware resources such as CPU, memory and storage. It provides processes, filesystems and interfaces for applications."),
    ("cache", "A cache stores frequently used data close to the consumer to reduce access latency. Caches trade extra memory for faster repeated reads."),
    ("REST", "REST is an architectural style for web APIs using resources identified by URLs and standard HTTP methods. Responses are commonly formatted as JSON."),
    ("JSON", "JSON is a lightweight text format for structured data built from objects, arrays, strings, numbers and booleans. It is widely used for API payloads."),
    ("tokenizer", "A tokenizer splits text into units called tokens that a language model processes. Training a tokenizer from a corpus builds a vocabulary of frequent pieces."),
    ("fine-tuning", "Fine-tuning continues training a pretrained model on a specific dataset or task. It adapts the weights while keeping most of the original knowledge."),
    ("BM25", "BM25 ranks documents against a query using term frequency, inverse document frequency and length normalization. It is a classic lexical retrieval algorithm."),
    ("sandbox", "A sandbox isolates program execution from the host system. It limits filesystem access, allowed commands, time and output to contain mistakes or malicious code."),
    ("variable", "A variable is a named place to store a value in a program. Its value can be read and updated as the program runs."),
    ("loop", "A loop repeats a block of code until a condition changes. In Python, for loops iterate over sequences while while loops run while a condition is true."),
    ("function", "A function is a reusable block of code that takes inputs, performs work and optionally returns a result. Functions make programs modular and easier to test."),
    ("list", "A list is an ordered collection of items in Python. You can append, index, slice and iterate over lists."),
    ("dictionary", "A dictionary stores key-value pairs for fast lookup by key. Python dictionaries are mutable and preserve insertion order."),
    ("thread", "A thread is a sequence of instructions scheduled independently within a process. Threads share memory, which makes coordination important."),
]

CODE_EXAMPLES: list[tuple[str, str, str]] = [
    ("Write a Python function named is_even(n) that returns True if n is even and False otherwise. Put it in a ```python code block.",
     "Even numbers have a remainder of zero when divided by two.",
     "```python\ndef is_even(n):\n    return n % 2 == 0\n```\nThe expression n % 2 == 0 returns True for even numbers."),
    ("Fix this Python bug and return the corrected complete code in a ```python block:\n```python\ndef add(a, b)\n    return a + b\n```",
     "A function definition in Python must end with a colon.",
     "```python\ndef add(a, b):\n    return a + b\n```\nThe colon was missing after the parameter list."),
    ("Write a Python function factorial(n) that returns n factorial.",
     "Use a loop that multiplies numbers from one up to n.",
     "```python\ndef factorial(n):\n    result = 1\n    for i in range(2, n + 1):\n        result *= i\n    return result\n```"),
    ("Write a Python function reverse_string(s) that reverses a string.",
     "Python slicing with step minus one reverses a sequence.",
     "```python\ndef reverse_string(s):\n    return s[::-1]\n```"),
    ("Write a Python function max_value(items) that returns the largest item in a list.",
     "Handle an empty list by returning None.",
     "```python\ndef max_value(items):\n    if not items:\n        return None\n    best = items[0]\n    for x in items[1:]:\n        if x > best:\n            best = x\n    return best\n```"),
    ("Write a Python function fibonacci(n) that returns the nth Fibonacci number.",
     "Build the sequence iteratively to keep it fast.",
     "```python\ndef fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a\n```"),
    ("Write a Python function count_words(text) that counts whitespace-separated words.",
     "Split the text on whitespace and take the length.",
     "```python\ndef count_words(text):\n    return len(text.split())\n```"),
    ("Write a Python function is_prime(n) that checks primality.",
     "Test divisors up to the square root of n.",
     "```python\ndef is_prime(n):\n    if n < 2:\n        return False\n    for d in range(2, int(n ** 0.5) + 1):\n        if n % d == 0:\n            return False\n    return True\n```"),
    ("Write a Python function sum_list(numbers) that returns the sum of a list.",
     "Use the built-in sum function.",
     "```python\ndef sum_list(numbers):\n    return sum(numbers)\n```"),
    ("Write a Python function greet(name) that returns a greeting string.",
     "Use an f-string to include the name.",
     "```python\ndef greet(name):\n    return f'Hello, {name}!'\n```"),
]

WORDS = ["READY", "YES", "HELLO", "DONE", "OK", "NEXORA", "TRUE", "PYTHON", "BLUE", "FES", "STOP"]
CODENAMES = ["Aurora-7", "Nimbus-3", "Sahara-9", "Atlas-2", "Nova-5", "Orion-1", "Zephyr-4", "Cedar-8", "Lumen-6", "Sable-0"]

# Conversational pairs (English + Moroccan Darija + Arabic) written from scratch.
CHAT_PAIRS: list[tuple[str, str]] = [
    ("hello", "Hello! I am NEXORA Mini, trained from scratch on this machine. How can I help you?"),
    ("hello nexora", "Hello! I am NEXORA Mini. Ask me a question or request some code."),
    ("hi", "Hi there! What would you like to talk about or build?"),
    ("hey", "Hey! I'm here and ready to help."),
    ("good morning", "Good morning! What are we working on today?"),
    ("good afternoon", "Good afternoon! How can I help you?"),
    ("good evening", "Good evening! What would you like to explore?"),
    ("how are you", "I am a small language model, so I don't have feelings, but I'm running well. How can I help you?"),
    ("who are you", "I am NEXORA Mini, a small transformer trained from scratch on this computer with local data."),
    ("what is your name", "My name is NEXORA Mini."),
    ("what can you do", "I can chat, explain basic concepts, solve simple arithmetic, write short Python functions and remember our conversation."),
    ("thank you", "You are welcome! Let me know if you need anything else."),
    ("thanks", "Happy to help! Ask me anything else."),
    ("bye", "Goodbye! Come back anytime."),
    ("goodbye", "See you soon!"),
    ("tell me a joke", "Why do programmers prefer dark mode? Because light attracts bugs."),
    ("give me a tip", "Start with a small working version, test it, then improve it step by step."),
    ("help me learn python", "Start with variables, loops and functions. Would you like a short example of a Python function?"),
    ("explain your answer", "Sure. I break the problem into small steps, then give a direct answer based on those steps."),
    ("salam", "Wa 3laykom s-salam! Ana NEXORA Mini, m-t3allem mn l-awal f had l-machine. Kif n9der n3awnek?"),
    ("salamu alaykum", "Wa 3laykom s-salam! Bghiti nchre7 lik chi fikra wala nktb lik chi code?"),
    ("kif dayrin", "L-hamdulillah, ana khdem w jahz. Kifach n9der n3awnek l-youm?"),
    ("kifach", "Ana hna! 3tini chi sou2al wala chi muhima w nbdaw."),
    ("chnta", "Ana NEXORA Mini, model sghir t3allem mn l-awal bta3lim f had l-ordinateur."),
    ("mnta", "Ana model dyal NEXORA AI, t3allem f l-machine dyalek bla models jahzin."),
    ("shukran", "3afwan! Ila 3tjt chi haja okhra, ana hna."),
    ("shukran bezzaf", "B l-khater, ana masrour n3awnek. Kifach nkmml?"),
    ("bghit nkhemmel m3ak", "Marhaban! N9der n3awnek f l-khataba, l-bramja, l-ma3loumat w l-tafkir. B chno nbdaw?"),
    ("3awd liya", "B chno bghiti n3awd? 3tini chi sou2al wla chi mawdou3 m3ayn."),
    ("3lmni python", "Nbdaw b mithal sghir: d = {'name': 'NEXORA', 'age': 1}. Python kay3tamed 3la l-indentation w kayn fih functions, loops w lists. Bghiti nktb lik chi function?"),
    ("kifach nktb chi function f python", "Tktb 'def' m3a l-ism dyal l-function w colon, ba3dha l-code b indentation. Mithal: def add(a, b): return a + b"),
    ("chno howa l-internet", "L-internet howa chabaka dyal ordinateurs kaytabadlo ma3loumat b protocol HTTP. Kaykhellik t-open sites, t-send messages w t-jib files."),
    ("chno howa l-code", "L-code howa instructions mktoubin b lougha dyal l-bramja (kif Python wala JavaScript) bash l-ordinateur y-fhem w y-dir chi khidma."),
    ("bghit chi mithal", "Mithal b Python: def is_even(n): return n % 2 == 0. Hadi kat-radd True ila l-3adad zoj."),
    ("kif n9der nbdaw chi projet", "Bda b fikra sghira w wade7a, khoddi chi file w ktb l-awwal fonction, w testiha qbel ma tzid. N9der n3awnek nktb l-bnya dyalha."),
    ("ma fhemtch", "La mushkil! Nchro7ha b tariqa absat w b mithal sghir. 3laych t-bghi n3awd?"),
    ("merci", "3afwan! Ana hna ila 3tejt chi haja okhra."),
    ("مرحبا", "أهلاً! أنا نيكسورا ميني، نموذج صغير تدرّب من الصفر على هذا الجهاز. كيف يمكنني مساعدتك؟"),
    ("من أنت", "أنا نيكسورا ميني، نموذج لغوي صغير تدرّب من البداية على هذا الحاسوب دون أوزان جاهزة."),
    ("كيف حالك", "أنا بخير وأعمل بشكل جيد. كيف يمكنني مساعدتك اليوم؟"),
    ("اشرح لي الذكاء الاصطناعي", "الذكاء الاصطناعي هو مجال يبني أنظمة تتعلم من البيانات لتقديم تنبؤات أو توليد نصوص. النماذج اللغوية تتعلم أنماط اللغة من أمثلة كثيرة."),
    ("شكرا", "عفواً! يسعدني مساعدتك في أي وقت."),
    ("اكتب لي دالة بيثون تجمع عددين", "```python\ndef add(a, b):\n    return a + b\n```\nهذه الدالة تأخذ عددين وتعيد مجموعهما."),
]

FOLLOWUPS: list[tuple[str, str, str, str]] = [
    ("My name is {name}.", "Nice to meet you, {name}!", "What is my name?", "Your name is {name}."),
    ("I am learning {topic}.", "Great choice! {topic} is useful to understand step by step.", "What am I learning?", "You are learning {topic}."),
    ("My project codename is {code}.", "I will remember {code}.", "What is my project codename?", "Your project codename is {code}."),
    ("I prefer short answers.", "Understood, I will keep my answers brief.", "What kind of answers do I prefer?", "You prefer short answers."),
]

TOPICS = ["Python", "math", "music", "history", "chemistry", "web design", "databases", "Arabic", "Darija"]
NAMES = ["Zakaria", "Yasmine", "Omar", "Salma", "Karim", "Nadia", "Mehdi", "Amina"]


def _simple_pair(rng: random.Random) -> tuple[str, str]:
    kind = rng.randrange(100)
    if kind < 20:  # arithmetic
        op = rng.choice(["+", "-", "*"])
        a, b = rng.randint(2, 29), rng.randint(2, 29)
        if op == "*":
            a, b = rng.randint(2, 19), rng.randint(2, 19)
        result = a + b if op == "+" else (a - b if op == "-" else a * b)
        style = rng.randrange(3)
        if style == 0:
            return f"Compute {a} {op} {b}. Respond with only the number.", f"{result}"
        if style == 1:
            return f"What is {a} {op} {b}?", f"{a} {op} {b} = {result}."
        return f"Solve this math problem step by step: {a} {op} {b}", f"{a} {op} {b} = {result}. The answer is {result}."

    if kind < 36:  # concepts
        name, desc = rng.choice(CONCEPTS)
        prompt = rng.choice([
            f"In two short sentences, explain what a {name} is.",
            f"Explain {name} clearly and briefly.",
            f"What is a {name}? Give a concise explanation.",
            f"Can you describe a {name} in simple terms?",
        ])
        return prompt, desc

    if kind < 50:  # code
        prompt, hint, answer = rng.choice(CODE_EXAMPLES)
        return prompt, answer if rng.random() < 0.8 else f"{hint}\n{answer}"

    if kind < 60:  # instruction following
        word = rng.choice(WORDS)
        prompt = rng.choice([
            f"Reply with exactly one word: {word}",
            f"Respond with only the word {word}.",
            f"Answer with exactly this word and nothing else: {word}",
        ])
        return prompt, word

    if kind < 68:  # context retention (single turn with prior context)
        code = rng.choice(CODENAMES)
        return (
            f"My project codename is {code}. Keep that in mind.\nUser: What is my project codename?",
            f"Your project codename is {code}.",
        )

    if kind < 82:  # multilingual conversational chat
        return rng.choice(CHAT_PAIRS)

    # general structured answers
    subj = rng.choice(TOPICS)
    return rng.choice([
        (f"Give one tip about {subj}.", f"A good tip for {subj}: start small, verify each step and keep the design simple."),
        (f"Why is {subj} useful?", f"{subj} is useful because it helps you build reliable skills with fewer surprises."),
        (f"Summarize the benefits of {subj} in one sentence.", f"{subj} makes learning clearer, faster and easier to maintain."),
        (f"What should I read about {subj}?", f"Start with a short beginner introduction to {subj}, then practice with small exercises."),
    ])


def build_pairs(count: int = 20000, seed: int = 42) -> list[dict]:
    """Generate message-list examples, including multi-turn chat continuations."""
    rng = random.Random(seed)
    pairs: list[dict] = []
    for _ in range(count):
        if rng.random() < 0.14:
            first, reply, follow, answer = rng.choice(FOLLOWUPS)
            fill = {"name": rng.choice(NAMES), "topic": rng.choice(TOPICS), "code": rng.choice(CODENAMES)}
            p1, r1, p2, a2 = (s.format(**fill) for s in (first, reply, follow, answer))
            if rng.random() < 0.5:
                msgs = [{"role": "user", "content": p2}, {"role": "assistant", "content": a2}]
            else:
                msgs = [
                    {"role": "user", "content": p1},
                    {"role": "assistant", "content": r1},
                    {"role": "user", "content": p2},
                    {"role": "assistant", "content": a2},
                ]
            pairs.append({"messages": msgs})
        else:
            p, c = _simple_pair(rng)
            pairs.append({"messages": [{"role": "user", "content": p}, {"role": "assistant", "content": c}]})
    return pairs


def format_messages(messages: list[dict]) -> str:
    """Exact chat format shared with native inference (app/ai/native.py)."""
    out = []
    for m in messages:
        tag = USER if m["role"] == "user" else ASSISTANT
        out.append(f"{tag}\n{m['content'].strip()}\n")
    return "".join(out) + f"{END}\n"


def format_example(prompt: str, completion: str) -> str:
    return format_messages([
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": completion},
    ])


def corpus_text(pairs: list[dict]) -> str:
    return "".join(format_messages(p["messages"]) for p in pairs)


def iter_batches(tokens: list[int], block_size: int, batch_size: int, seed: int = 0) -> Iterator[tuple[list[list[int]], list[list[int]]]]:
    rng = random.Random(seed)
    n = len(tokens) - block_size - 1
    for _ in range(batch_size):
        i = rng.randint(0, max(0, n))
        yield tokens[i : i + block_size], tokens[i + 1 : i + block_size + 1]
