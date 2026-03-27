import pytest

from app.mcp.rfem_client import RFEMClient


def test_rfem_client_build_and_analyze():
    client = RFEMClient()

    material_id = client.create_material('TC13')
    section_id = client.create_section('RECT_120x300', material_id)
    n1 = client.create_node(0.0, 0.0, 0.0)
    n2 = client.create_node(5.0, 0.0, 0.0)
    member_id = client.create_member(n1, n2, section_id)

    client.apply_nodal_support(n1, 'fixed_xyz')
    client.apply_nodal_support(n2, 'fixed_yz')
    client.apply_member_load(member_id, -8.0)

    assert client.run_analysis() is True

    result = client.get_internal_forces(member_id)
    assert result.max_bending_moment_kn_m > 0
    assert result.max_deflection_mm > 0


def test_rfem_client_raises_when_no_results():
    client = RFEMClient()
    with pytest.raises(LookupError):
        client.get_internal_forces(1)


def test_rfem_client_checksum_and_connection_guard():
    client = RFEMClient()
    m = client.create_material('TC13')
    checksum_before = client.model_checksum()
    client.create_section('RECT_120x300', m)
    checksum_after = client.model_checksum()

    assert checksum_before != checksum_after
    assert client.verify_checksum(checksum_after) is True

    client.disconnect()
    assert client.heartbeat() is False
    with pytest.raises(ConnectionError):
        client.create_node(0.0, 0.0, 0.0)

    assert client.reconnect() is True
    assert client.heartbeat() is True
