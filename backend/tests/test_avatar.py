"""Each person has their own profile photo."""

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
URL = "/v1/me/avatar"


def test_each_person_has_their_own_photo(client, issuer):
    ada = issuer.headers("ada", customer="customer-a")
    bob = issuer.headers("bob", customer="customer-a")
    other_customer = issuer.headers("ada", customer="customer-b")
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=ada).status_code == 404

    # the format comes from the bytes, not from the header
    sent = {**ada, "Content-Type": "image/jpeg"}
    for _ in range(2):
        assert client.put(URL, content=PNG, headers=sent).status_code == 204
    photo = client.get(URL, headers=ada)
    assert (photo.content, photo.headers["content-type"]) == (PNG, "image/png")
    assert client.get(URL, headers=bob).status_code == 404
    assert client.get(URL, headers=other_customer).status_code == 404

    assert client.put(URL, content=b"<svg/>", headers=ada).status_code == 415
    assert client.put(URL, content=PNG + b"\x00" * (512 * 1024), headers=ada).status_code == 413
    assert client.delete(URL, headers=bob).status_code == 204
    assert client.delete(URL, headers=other_customer).status_code == 204
    assert client.get(URL, headers=ada).content == PNG
    assert client.delete(URL, headers=ada).status_code == 204
    assert client.get(URL, headers=ada).status_code == 404
