"""Stage the exact tested RC3 payload for a Windows SDK MakeAppx packaging trial.
No signature, account enrollment, publishing or trust-store change is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib

ZIP_SHA = '181e7bd1b142cbadfffd302220d99161c6ae13f3381face3dafef57edcf07c24'
EXE_SHA = '8bd0bfbb50bdf8d690a94b70c556aae496fda1dae5b38acc993e89f86cbe28e1'
FOUNDATION = 'http://schemas.microsoft.com/appx/manifest/foundation/windows10'
UAP = 'http://schemas.microsoft.com/appx/manifest/uap/windows10'
UAP5 = 'http://schemas.microsoft.com/appx/manifest/uap/windows10/5'
DESKTOP4 = 'http://schemas.microsoft.com/appx/manifest/desktop/windows10/4'
RESCAP = 'http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities'
for prefix, uri in [('',FOUNDATION), ('uap',UAP), ('uap5',UAP5), ('desktop4',DESKTOP4), ('rescap',RESCAP)]:
    ET.register_namespace(prefix,uri)

def sub(parent, ns, tag, attributes=None, content=None):
    child = ET.SubElement(parent,f'{{{ns}}}{tag}',attributes or {})
    child.text = content
    return child

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def logo(path, size):
    # Native geometric mark: a blue ring on a dark square, no external assets.
    data = bytearray()
    for y in range(size):
        data.append(0)
        for x in range(size):
            r = ((x+.5-size/2)**2 + (y+.5-size/2)**2)**.5 / size
            data.extend((78,215,232) if .23 < r < .35 else (15,30,52))
    def chunk(kind, value):
        return struct.pack('>I',len(value))+kind+value+struct.pack('>I',zlib.crc32(kind+value)&0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data,9))+chunk(b'IEND',b''))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--zip',required=True,type=Path)
    p.add_argument('--stage',required=True,type=Path)
    p.add_argument('--identity',default='OMNI.StorePreview')
    p.add_argument('--publisher',default='CN=OMNI Development Preview')
    p.add_argument('--publisher-display',default='OMNI Development Preview')
    p.add_argument('--display-name',default='OMNI Testing Preview')
    p.add_argument('--version',default='0.1.3.0')
    a=p.parse_args()
    if sha(a.zip)!=ZIP_SHA: raise SystemExit('RC3 ZIP digest mismatch')
    if a.stage.exists(): raise SystemExit('Use a fresh stage directory')
    a.stage.mkdir(parents=True)
    with zipfile.ZipFile(a.zip) as z:
        for entry in z.infolist():
            path=PurePosixPath(entry.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in entry.filename or ':' in entry.filename:
                raise ValueError('Unsafe archive path')
            if entry.is_dir(): continue
            if path.name in ['AppxManifest.xml','AppxBlockMap.xml','AppxSignature.p7x'] or entry.filename.startswith('Assets/'):
                raise ValueError('Package metadata collision')
            dst=a.stage.joinpath(*path.parts)
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(z.read(entry))
    if sha(a.stage/'OMNI.exe')!=EXE_SHA: raise SystemExit('Executable digest mismatch')
    manifest=ET.Element(f'{{{FOUNDATION}}}Package',{'IgnorableNamespaces':'uap uap5 desktop4 rescap'})
    sub(manifest,FOUNDATION,'Identity',{'Name':a.identity,'Publisher':a.publisher,'Version':a.version,'ProcessorArchitecture':'x64'})
    props=sub(manifest,FOUNDATION,'Properties')
    sub(props,FOUNDATION,'DisplayName',content=a.display_name)
    sub(props,FOUNDATION,'PublisherDisplayName',content=a.publisher_display)
    sub(props,FOUNDATION,'Logo',content='Assets\\StoreLogo.png')
    deps=sub(manifest,FOUNDATION,'Dependencies')
    sub(deps,FOUNDATION,'TargetDeviceFamily',{'Name':'Windows.Desktop','MinVersion':'10.0.19041.0','MaxVersionTested':'10.0.26100.0'})
    resources=sub(manifest,FOUNDATION,'Resources')
    sub(resources,FOUNDATION,'Resource',{'Language':'en-us'})
    applications=sub(manifest,FOUNDATION,'Applications')
    app=sub(applications,FOUNDATION,'Application',{'Id':'OMNI','Executable':'OMNI.exe','EntryPoint':'Windows.FullTrustApplication',f'{{{DESKTOP4}}}Subsystem':'console',f'{{{DESKTOP4}}}SupportsMultipleInstances':'true'})
    sub(app,UAP,'VisualElements',{'DisplayName':a.display_name,'Description':'Local desktop assistant testing preview','BackgroundColor':'#0F1E34','Square150x150Logo':'Assets\\Square150x150Logo.png','Square44x44Logo':'Assets\\Square44x44Logo.png'})
    ext=sub(sub(app,FOUNDATION,'Extensions'),UAP5,'Extension',{'Category':'windows.appExecutionAlias','Executable':'OMNI.exe','EntryPoint':'Windows.FullTrustApplication'})
    alias=sub(ext,UAP5,'AppExecutionAlias',{f'{{{DESKTOP4}}}Subsystem':'console'})
    sub(alias,UAP5,'ExecutionAlias',{'Alias':'omni.exe'})
    sub(sub(manifest,FOUNDATION,'Capabilities'),RESCAP,'Capability',{'Name':'runFullTrust'})
    ET.indent(manifest)
    ET.ElementTree(manifest).write(a.stage/'AppxManifest.xml',encoding='utf-8',xml_declaration=True)
    assets=a.stage/'Assets'; assets.mkdir()
    for size,name in [(50,'StoreLogo'),(44,'Square44x44Logo'),(150,'Square150x150Logo')]: logo(assets/(name+'.png'),size)
    (a.stage/'STORE-PREVIEW.txt').write_text('Packaging feasibility trial only. The contained executable is the exact OMNI RC3 testing payload. No Microsoft Store certification or signature has been obtained. Do not sideload or distribute this draft.\n',encoding='utf-8')
    print(json.dumps({'identity':a.identity,'version':a.version,'architecture':'x64','source_zip_sha256':ZIP_SHA,'exe_sha256':EXE_SHA,'files':sum(f.is_file() for f in a.stage.rglob('*'))},indent=2))
if __name__=='__main__': main()
