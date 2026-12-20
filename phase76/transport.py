"""Bind only the published origins. TLS trust is scoped to the selected study host."""
from pathlib import Path
from ipaddress import ip_address
from datetime import datetime,timedelta,timezone
import ssl,os
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec

PORTS={'customer':8711,'restaurant':8712,'rider':8713}
def certificate(host,test):
    root=Path('/store')
    ca,cert,key,config=[root/n for n in ('ca.crt','server.crt','server.key','tls-host')]
    now=datetime.now(timezone.utc)
    if (all(p.exists() for p in (ca,cert,key,config)) and config.read_text()==host
        and x509.load_pem_x509_certificate(cert.read_bytes()).not_valid_after_utc>now+timedelta(hours=2)):return
    def name(s):return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,s)])
    signer=ec.generate_private_key(ec.SECP256R1())
    leaf=ec.generate_private_key(ec.SECP256R1())
    issuer=name('Tiffin Lane private study '+host)
    def base(subject,public):
        return (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(public)
                .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5))
                .not_valid_after(now+timedelta(days=14)))
    chain=(base(issuer,signer.public_key()).add_extension(x509.BasicConstraints(ca=True,path_length=0),True)
        .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),True)
        .sign(signer,hashes.SHA256()))
    names=[x509.IPAddress(ip_address(host))]
    if host!='127.0.0.1':names.append(x509.IPAddress(ip_address('127.0.0.1')))
    if test:names.append(x509.DNSName('api'))
    signed=(base(name(host),leaf.public_key()).add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
        .add_extension(x509.SubjectAlternativeName(names),False)
        .add_extension(x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]),False)
        .sign(signer,hashes.SHA256()))
    pem=serialization.Encoding.PEM
    ca.write_bytes(chain.public_bytes(pem))
    cert.write_bytes(signed.public_bytes(pem))
    key.write_bytes(leaf.private_bytes(pem,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    key.chmod(0o600)
    config.write_text(host)
    # The issuer key is deliberately never stored.

class Network:
    def __init__(self):
        self.host=os.environ['SHOP_HOST']
        self.mode=os.environ['SHOP_MODE']
        self.tls=None
        if self.mode not in ('local','test','lan'):raise ValueError('Unknown mode')
        if self.mode=='local' and self.host!='127.0.0.1':raise ValueError('Local HTTP is loopback only')
        if self.mode!='local':
            certificate(self.host,self.mode=='test')
            self.tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.tls.minimum_version=ssl.TLSVersion.TLSv1_2
            self.tls.load_cert_chain('/store/server.crt','/store/server.key')
    def address(self,role):return '0.0.0.0',PORTS[role]
    def configure(self,server,role):
        port=PORTS[role]
        server.authority=f'{self.host}:{port}'
        server.hosts={server.authority,f'127.0.0.1:{port}'}
        if self.mode=='test':server.hosts.add(f'api:{port}')
        external=os.environ.get('EXTERNAL_BASE','871')
        if external in ('1871','2871'):server.hosts.add(f'127.0.0.1:{external}{port%10}')
        server.scheme='https' if self.tls else 'http'
        server.tls=self.tls
