import socket
import ssl
import tkinter
import tkinter.font


class URL:
    def __init__(self, url):
        """
        주어진 url을 가지고 scheme, host, port, path 필드 생성
        """
        self.scheme, url = url.split("://", 1)
        assert self.scheme in ["http", "https"]

        if "/" not in url:
            url = url + "/"

        self.host, url = url.split("/", 1)

        self.path = "/" + url

        if self.scheme == "http":
            self.port = 80
        elif self.scheme == "https":
            self.port = 443

        if ":" in self.host:
            self.host, port = self.host.split(":", 1)
            self.port = int(port)

    # HTTP GET 요청 후 응답 반환
    def request(self):
        # 소켓 생성
        s = socket.socket(
            family=socket.AF_INET,  # 네트워크 주소의 형식: AF_INET -> IPv4
            type=socket.SOCK_STREAM,  # 대화의 종류: SOCK_STREAM -> 임의의 크기의 데이터 전송 or SOCK_DGRAM -> 고정된 크기의 데이터 전송
            proto=socket.IPPROTO_TCP,  # 프로토콜: IPPROTO_TCP -> TCP
        )

        # 소켓 연결
        s.connect(
            (self.host, self.port)
        )  # 괄호가 두 개인 이유?: connect 메서드는 주소 패밀리에 따라 인자가 다르기 때문에 tuple로 인자를 전달 받음.

        if self.scheme == "https":
            ctx = ssl.create_default_context()
            s = ctx.wrap_socket(s, server_hostname=self.host)

        # 요청
        # \n 대신 \r\n을 사용하는 이유?: HTTP 명세(RFC)에서 줄바꿈을 \r\n (CRLF) 으로 정의했기 때문임.
        request = "GET {} HTTP/1.0\r\n".format(self.path)  # 요청 라인
        request += "Host: {}\r\n".format(self.host)  # 헤더
        request += "\r\n"  # 헤더의 끝
        s.send(request.encode("utf8"))  # str 타입을 byte 타입으로 변환

        # 응답 읽고 저장
        response = s.makefile(
            "r", encoding="utf8", newline="\r\n"
        )  # 반복적으로 들어오는 데이터 청크를 수집하는 루프를 makefile이 처리해줌.

        # 응답 status line 처리
        statusline = response.readline()  # 예시: HTTP/1.0 200 OK\r\n
        version, status, explanation = statusline.split(" ", 2)

        # 응답 헤더 처리
        response_headers = {}
        while True:
            line = response.readline()
            if line == "\r\n":
                break
            header, value = line.split(":", 1)
            response_headers[header.casefold()] = value.strip()

        """
        응답 body가 특수하게 인코딩되어 있다는 걸 알려주는 헤더
        이 예제에선 처리하지 않는다고 단언
        """
        assert "transfer-encoding" not in response_headers
        assert "content-encoding" not in response_headers

        body = response.read()
        s.close()

        return body


class Text:
    def __init__(self, text, parent):
        self.text = text
        self.children = []  # Text 노드는 리프 노드이기 때문에 자식이 없지만, Element 노드와 일관성을 위해 children 추가
        self.parent = parent

    def __repr__(self):
        return repr(self.text)


class Element:
    def __init__(self, tag, attributes, parent):
        self.tag = tag
        self.attributes = attributes
        self.children = []
        self.parent = parent

    def __repr__(self):
        return "<" + self.tag + ">"


class HTMLParser:
    def __init__(self, body):
        self.body = body
        self.unfinished = []

    SELF_CLOSING_TAGS = [
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "parma",
        "source",
        "track",
        "wbr",
    ]

    def get_attributes(self, text):
        parts = text.split()
        tag = parts[0].casefold()
        attributes = {}
        for attrpair in parts[1:]:
            if "=" in attrpair:
                key, value = attrpair.split("=", 1)
                if len(value) > 2 and value[0] in ["'", '"']:
                    value = value[1:-1]
                attributes[key.casefold()] = value
            else:
                attributes[attrpair.casefold()] = ""
        return tag, attributes

    def add_text(self, text):
        if text.isspace():  # 개행문자 건너뛰기
            return
        self.implicit_tags(None)
        parent = self.unfinished[-1]
        node = Text(text, parent)
        parent.children.append(node)

    def add_tag(self, tag):
        tag, attributes = self.get_attributes(tag)
        if tag.startswith("!"):  # !DOCTYPE 태그, <!-- --> 주석 태그 삭제
            return
        self.implicit_tags(tag)

        if tag.startswith("/"):
            if len(self.unfinished) == 1:
                return  # 가장 마지막 태그 예외 처리(자식 없는 경우)
            node = self.unfinished.pop()
            parent = self.unfinished[-1]
            parent.children.append(node)
        elif tag in self.SELF_CLOSING_TAGS:
            parent = self.unfinished[-1]
            node = Element(tag, attributes, parent)
            parent.children.append(node)
        else:
            parent = (
                self.unfinished[-1] if self.unfinished else None
            )  # 가장 처음 태그 예외 처리(부모 없는 경우)
            node = Element(tag, attributes, parent)
            self.unfinished.append(node)

    def parse(self):
        text = ""
        in_tag = False
        for c in self.body:
            if c == "<":
                in_tag = True
                if text:
                    self.add_text(text)
                text = ""
            elif c == ">":
                in_tag = False
                self.add_tag(text)
                text = ""
            else:
                text += c
        if not in_tag and text:
            self.add_text(text)
        return self.finish()

    def finish(self):
        if not self.unfinished:
            self.implicit_tags(None)
        while len(self.unfinished) > 1:
            node = self.unfinished.pop()
            parent = self.unfinished[-1]
            parent.children.append(node)
        return self.unfinished.pop()

    HEAD_TAGS = [
        "base",
        "basefont",
        "bgsound",
        "noscript",
        "link",
        "meta",
        "title",
        "style",
        "script",
    ]

    def implicit_tags(self, tag):
        while True:
            open_tags = [node.tag for node in self.unfinished]
            if (
                open_tags == [] and tag != "html"
            ):  # 최상위 <html> 태그가 없으면 자동 삽입
                self.add_tag("html")
            elif open_tags == ["html"] and tag not in [
                "head",
                "body",
                "/html",
            ]:  # <head> 또는 <body>가 없으면, 태그 종류에 따라 삽입
                if tag in self.HEAD_TAGS:
                    self.add_tag("head")
                else:
                    self.add_tag("body")
            elif (
                open_tags == ["html", "head"] and tag not in ["/head"] + self.HEAD_TAGS
            ):  # head에 속하지 않는 태그가 오면 </head>를 삽입해서 head를 닫음
                self.add_tag("/head")
            else:
                break


def print_tree(node, indent=0):
    print(" " * indent, node)
    for child in node.children:
        print_tree(child, indent + 2)


WIDTH, HEIGHT = 800, 600
HSTEP, VSTEP = 13, 18
SCROLL_STEP = 100


class Browser:
    def __init__(self):
        self.window = tkinter.Tk()  # 창을 생성
        self.canvas = tkinter.Canvas(
            self.window, width=WIDTH, height=HEIGHT
        )  # 창에 대한 캔버스 생성
        self.canvas.pack()  # 캔버스를 창에 배치
        self.scroll = 0
        self.window.bind(
            "<Down>", self.scrolldown
        )  # 아래쪽 화살표 키에 이벤트 리스너 바인딩
        self.window.bind(
            "<Up>", self.scrollup
        )  # 아래쪽 화살표 키에 이벤트 리스너 바인딩

    # 스크롤을 내리는 이벤트 리스너
    def scrolldown(self, e):
        self.scroll += SCROLL_STEP
        self.draw()

    # 스크롤을 올리는 이벤트 리스너
    def scrollup(self, e):
        self.scroll = max(0, self.scroll - SCROLL_STEP)
        self.draw()

    # 요청 -> 응답 본문의 텍스트 추출 -> 디스플레이 리스트 생성 -> 그리기
    def load(self, url):
        body = url.request()
        self.nodes = HTMLParser(body).parse()
        # print_tree(nodes) # 디버깅함수
        # 화면에 그려야할 요소의 집합인 디스플레이 리스트를 생성
        self.display_list = Layout(self.nodes).display_list
        self.draw()

    def draw(self):
        self.canvas.delete("all")  # draw가 요청되면 기존의 그림은 삭제하고 새로 그림
        for x, y, word, font in self.display_list:
            """
            일반적으로 그래픽 애플리케이션은 frame rate를 60Hz 이내에 다시 그리는 것을 목표로 함
            이에 따라 16ms(60분의 1초)를 animation frame budget이라고 함.
            """
            if (
                y > self.scroll + HEIGHT
            ):  # 최적화: 글자가 y 방향으로 화면 밖 아래에 있는 경우 그리지 않음
                continue
            if (
                y + VSTEP < self.scroll
            ):  # 최적화: 글자가 y 방향으로 화면 밖 위에 있는 경우 그리지 않음
                continue
            self.canvas.create_text(
                x, y - self.scroll, text=word, font=font, anchor="nw"
            )  # y값은 디스플레이 리스트에서 정의된 절대적 위치와 스크롤을 계산한 결과


FONTS = {}  # 폰트 캐싱을 위한 딕셔너리


def get_font(size, weight, style):
    key = (size, weight, style)
    if key not in FONTS:
        font = tkinter.font.Font(size=size, weight=weight, slant=style)
        label = tkinter.Label(font=font)
        FONTS[key] = (font, label)
    return FONTS[key][0]


class Layout:
    def __init__(self, tree):
        self.display_list = []
        self.size = 12
        self.style = "roman"  # roman | italic
        self.weight = "normal"  # normal | bold
        self.line = []
        self.cursor_x = HSTEP
        self.cursor_y = VSTEP

        self.recurse(tree)
        self.flush()

    def recurse(self, tree):
        if isinstance(tree, Text):
            for word in tree.text.split():
                self.word(word)
        else:
            self.open_tag(tree.tag)
            for child in tree.children:
                self.recurse(child)
            self.close_tag(tree.tag)

    def open_tag(self, tag):
        if tag == "i":
            self.style = "italic"
        elif tag == "b":
            self.weight = "bold"
        elif tag == "small":
            self.size -= 2
        elif tag == "big":
            self.size += 4
        elif tag == "br":
            self.flush()

    def close_tag(self, tag):
        if tag == "i":
            self.style = "roman"
        elif tag == "b":
            self.weight = "normal"
        elif tag == "small":
            self.size += 2
        elif tag == "big":
            self.size -= 4
        elif tag == "p":
            self.flush()
            self.cursor_y += VSTEP

    def word(self, word):
        font = get_font(size=self.size, weight=self.weight, style=self.style)
        word_width = font.measure(word)
        if self.cursor_x + word_width >= WIDTH - HSTEP:
            self.flush()
        self.line.append((self.cursor_x, word, font))
        self.cursor_x += word_width + font.measure(" ")

    def flush(self):
        if not self.line:
            return
        metrics = [font.metrics() for x, word, font in self.line]
        max_ascent = max([metric["ascent"] for metric in metrics])

        baseline = self.cursor_y + 1.25 * max_ascent

        for x, word, font in self.line:
            y = baseline - font.metrics("ascent")
            self.display_list.append((x, y, word, font))

        max_descent = max([metric["descent"] for metric in metrics])
        self.cursor_y = baseline + 1.25 * max_descent

        self.cursor_x = HSTEP
        self.line = []


if __name__ == "__main__":
    import sys

    # CLI에서 첫번째 인자를 읽어서 URL로 사용
    Browser().load(URL(sys.argv[1]))
    """
    # mainloop의 pseudo code
    # 이벤트 루프
    while True:
        for evt in pendingEvents(): # OS에서 마우스 클릭 등 쌓여 있는 최근 이벤트를 얻음
            handleEvent(evt) # 이벤트를 처리해 앱의 상태를 업데이트
        drawScreen() # 창을 그림
    """
    tkinter.mainloop()
