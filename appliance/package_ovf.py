"""Wrap a prepared 12 GiB streamOptimized VMDK for VMware deployment."""
from pathlib import Path
import hashlib
import zipfile
import tarfile
import xml.etree.ElementTree as ET

name='Fly-IT-Center-2.5.0'
disk=Path(name+'.vmdk')
ovf=Path(name+'.ovf')
manifest=Path(name+'.mf')
ovf.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<Envelope xmlns="http://schemas.dmtf.org/ovf/envelope/1"
 xmlns:ovf="http://schemas.dmtf.org/ovf/envelope/1"
 xmlns:rasd="http://schemas.dmtf.org/wbem/wscim/1/cim-schema/2/CIM_ResourceAllocationSettingData"
 xmlns:vssd="http://schemas.dmtf.org/wbem/wscim/1/cim-schema/2/CIM_VirtualSystemSettingData"
 xmlns:vmw="http://www.vmware.com/schema/ovf">
 <References><File ovf:href="{disk.name}" ovf:id="file1" ovf:size="{disk.stat().st_size}"/></References>
 <DiskSection>
  <Info>System and data disk</Info>
  <Disk ovf:capacity="12" ovf:capacityAllocationUnits="byte * 2^30" ovf:diskId="vmdisk1" ovf:fileRef="file1" ovf:format="http://www.vmware.com/interfaces/specifications/vmdk.html#streamOptimized"/>
 </DiskSection>
 <NetworkSection><Info>Management network</Info>
  <Network ovf:name="Management"><Description>Private management VLAN, DHCP or console IPv4</Description></Network>
 </NetworkSection>
 <VirtualSystem ovf:id="{name}">
  <Info>Fly IT Center 2.5.0</Info>
  <Name>{name}</Name>
  <OperatingSystemSection ovf:id="96" vmw:osType="other3xLinux64Guest">
   <Info>Debian GNU/Linux 13 amd64</Info>
   <Description>Debian GNU/Linux 13 (64-bit)</Description>
  </OperatingSystemSection>
  <VirtualHardwareSection>
   <Info>Virtual hardware</Info>
   <System>
    <vssd:ElementName>Virtual Hardware Family</vssd:ElementName>
    <vssd:InstanceID>0</vssd:InstanceID>
    <vssd:VirtualSystemIdentifier>{name}</vssd:VirtualSystemIdentifier>
    <vssd:VirtualSystemType>vmx-13</vssd:VirtualSystemType>
   </System>
   <Item>
    <rasd:AllocationUnits>hertz * 10^6</rasd:AllocationUnits>
    <rasd:Description>Number of Virtual CPUs</rasd:Description>
    <rasd:ElementName>2 virtual CPUs</rasd:ElementName>
    <rasd:InstanceID>1</rasd:InstanceID>
    <rasd:ResourceType>3</rasd:ResourceType>
    <rasd:VirtualQuantity>2</rasd:VirtualQuantity>
   </Item>
   <Item>
    <rasd:AllocationUnits>byte * 2^20</rasd:AllocationUnits>
    <rasd:Description>Memory Size</rasd:Description>
    <rasd:ElementName>2048 MB</rasd:ElementName>
    <rasd:InstanceID>2</rasd:InstanceID>
    <rasd:ResourceType>4</rasd:ResourceType>
    <rasd:VirtualQuantity>2048</rasd:VirtualQuantity>
   </Item>
   <Item>
    <rasd:Address>0</rasd:Address>
    <rasd:Description>SCSI Controller</rasd:Description>
    <rasd:ElementName>SCSI controller 0</rasd:ElementName>
    <rasd:InstanceID>3</rasd:InstanceID>
    <rasd:ResourceSubType>lsilogic</rasd:ResourceSubType>
    <rasd:ResourceType>6</rasd:ResourceType>
   </Item>
   <Item>
    <rasd:AddressOnParent>0</rasd:AddressOnParent>
    <rasd:ElementName>Hard disk 1</rasd:ElementName>
    <rasd:HostResource>ovf:/disk/vmdisk1</rasd:HostResource>
    <rasd:InstanceID>4</rasd:InstanceID>
    <rasd:Parent>3</rasd:Parent>
    <rasd:ResourceType>17</rasd:ResourceType>
   </Item>
   <Item>
    <rasd:AutomaticAllocation>true</rasd:AutomaticAllocation>
    <rasd:Connection>Management</rasd:Connection>
    <rasd:Description>Management NIC</rasd:Description>
    <rasd:ElementName>Network adapter 1</rasd:ElementName>
    <rasd:InstanceID>5</rasd:InstanceID>
    <rasd:ResourceSubType>E1000</rasd:ResourceSubType>
    <rasd:ResourceType>10</rasd:ResourceType>
   </Item>
   <vmw:Config ovf:required="false" vmw:key="firmware" vmw:value="bios"/>
  </VirtualHardwareSection>
 </VirtualSystem>
</Envelope>
""")
ET.parse(ovf)
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
manifest.write_text(''.join(f'SHA256({path.name})= {digest(path)}\n' for path in [ovf,disk]))
target=Path('/workspace')
bundle=target/(name+'-OVF.zip')
ova=target/(name+'.ova')
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_STORED) as archive, tarfile.open(ova,'w',format=tarfile.USTAR_FORMAT) as tar:
    for item in (ovf,manifest,disk):
        archive.write(item)
        tar.add(item)
for item in (bundle,ova):
    Path(str(item)+'.sha256').write_text(digest(item)+'  '+item.name+'\n')
