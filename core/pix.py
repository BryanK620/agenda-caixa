"""Pix estático no padrão BR Code (EMV). Não confirma o pagamento sozinho."""
import unicodedata
import qrcode
import qrcode.image.svg
from django.conf import settings

def campo(id, valor):
    return f"{id}{len(valor):02}{valor}"

def ascii_curto(texto, limite):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()[:limite]

def crc16(texto):
    crc = 0xFFFF
    for byte in texto.encode():
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return f"{crc:04X}"

def payload(chave, nome, cidade, valor, txid):
    dados = (campo("00", "01") + campo("26", campo("00", "br.gov.bcb.pix") + campo("01", chave))
        + campo("52", "0000") + campo("53", "986") + campo("54", f"{valor:.2f}") + campo("58", "BR")
        + campo("59", ascii_curto(nome, 25)) + campo("60", ascii_curto(cidade, 15))
        + campo("62", campo("05", txid)) + "6304")
    return dados + crc16(dados)

def qr_svg(valor, txid):
    if not settings.PIX_CHAVE:
        return "", ""
    texto = payload(settings.PIX_CHAVE, settings.PIX_NOME, settings.PIX_CIDADE, valor, txid)
    img = qrcode.make(texto, image_factory=qrcode.image.svg.SvgPathImage, box_size=10)
    return img.to_string(encoding="unicode"), texto
