import socket
import ssl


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


# 응답 본문의 HTML을 출력하는 함수
def show(body):
    # 태그 안에 있지 않은 글자를 출력
    in_tag = False
    for c in body:
        if c == "<":
            in_tag = True
        elif c == ">":
            in_tag = False
        elif not in_tag:
            print(c, end="")


# HTTP 요청과 HTML 출력 함수를 묶어 웹페이지를 로드하는 함수
def load(url):
    body = url.request()
    show(body)


if __name__ == "__main__":
    import sys

    # CLI에서 첫번째 인자를 읽어서 URL로 사용
    load(URL(sys.argv[1]))
