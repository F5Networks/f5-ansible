#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: bigip_dns_tsig_key
short_description: Manage TSIG keys on a BIG-IP
description:
  - Manage Transaction Signature (TSIG) keys on a BIG-IP.
  - TSIG keys authenticate the zone transfers and NOTIFY messages exchanged between a BIG-IP
    and its DNS servers. They are referenced by the C(tsig_key) option of the C(bigip_dns_nameserver)
    module and the C(tsig_server_key) option of the C(bigip_dns_zone) module, which together
    make up DNS Express.
version_added: "1.43.0"
options:
  name:
    description:
      - Specifies the name of the TSIG key.
    type: str
    required: True
  algorithm:
    description:
      - Specifies the algorithm used to generate the key.
      - When creating a new TSIG key and this option is not specified, the BIG-IP
        uses its default of C(hmacmd5).
    type: str
    choices:
      - hmacmd5
      - hmacsha1
      - hmacsha256
  secret:
    description:
      - Specifies the shared secret of the key, as a string. It must match the secret
        of the same key on the DNS servers that exchange messages with the BIG-IP.
      - This option is required when creating a new TSIG key.
      - This module does not compare C(secret) with the value configured on the BIG-IP.
        See C(update_secret) for how the secret of an existing key is changed.
      - The secret is never returned by this module.
    type: str
  update_secret:
    description:
      - Controls when the module sends C(secret) to the BIG-IP.
      - When C(on_create), the secret is only set when the TSIG key is created. This keeps
        the module idempotent, and a change to C(secret) is ignored for existing keys.
      - When C(always), the secret is sent on every run in which C(secret) is specified, and
        the module reports a change every time.
      - Use C(always) to rotate the secret of an existing key.
    type: str
    choices:
      - always
      - on_create
    default: on_create
  description:
    description:
      - Specifies a user-defined description of the TSIG key.
      - To remove the description, specify an empty string or C(none).
    type: str
  app_service:
    description:
      - Specifies the name of the application service to which the TSIG key belongs.
      - If the C(strict-updates) option is enabled on the application service that owns
        the key, only that application service can modify or delete the key.
      - To remove the TSIG key from its application service, specify an empty string
        or C(none).
    type: str
  state:
    description:
      - When C(present), ensures the TSIG key exists.
      - When C(absent), ensures the TSIG key does not exist.
    type: str
    choices:
      - present
      - absent
    default: present
  partition:
    description:
      - Device partition to manage resources on.
    type: str
    default: Common
extends_documentation_fragment: f5networks.f5_modules.f5
author:
  - Custom F5 Module (@f5networks)
'''

EXAMPLES = r'''
- name: Create a TSIG key
  bigip_dns_tsig_key:
    name: axfr_key
    algorithm: hmacsha256
    secret: c2VjcmV0a2V5MTIzNDU2Nzg5MDEyMzQ1Njc4OTA=
    description: Key shared with the primary DNS server
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Rotate the secret of an existing TSIG key
  bigip_dns_tsig_key:
    name: axfr_key
    secret: bmV3c2VjcmV0a2V5MTIzNDU2Nzg5MDEyMzQ1Njc4
    update_secret: always
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Change the algorithm and remove the description of a TSIG key
  bigip_dns_tsig_key:
    name: axfr_key
    algorithm: hmacsha1
    description: none
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Remove a TSIG key
  bigip_dns_tsig_key:
    name: axfr_key
    state: absent
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost
'''

RETURN = r'''
algorithm:
  description: The algorithm used by the TSIG key.
  returned: changed
  type: str
  sample: hmacsha256
description:
  description: The description of the TSIG key.
  returned: changed
  type: str
  sample: Key shared with the primary DNS server
app_service:
  description: The application service to which the TSIG key belongs.
  returned: changed
  type: str
  sample: /Common/good_service.app/good_service
'''
from datetime import datetime

from ansible.module_utils.basic import (
    AnsibleModule, env_fallback
)

from ..module_utils.bigip import F5RestClient
from ..module_utils.common import (
    F5ModuleError, AnsibleF5Parameters, transform_name, f5_argument_spec
)
from ..module_utils.compare import cmp_str_with_none
from ..module_utils.icontrol import tmos_version
from ..module_utils.teem import send_teem


class Parameters(AnsibleF5Parameters):
    api_map = {
        'appService': 'app_service',
    }

    api_attributes = [
        'algorithm',
        'appService',
        'description',
        'secret',
    ]

    returnables = [
        'algorithm',
        'app_service',
        'description',
    ]

    updatables = [
        'algorithm',
        'app_service',
        'description',
        'secret',
    ]


class ApiParameters(Parameters):
    pass


class ModuleParameters(Parameters):
    @property
    def description(self):
        if self._values['description'] is None:
            return None
        elif self._values['description'] in ['none', '']:
            return ''
        return self._values['description']

    @property
    def app_service(self):
        if self._values['app_service'] is None:
            return None
        elif self._values['app_service'] in ['none', '']:
            return ''
        return self._values['app_service']


class Changes(Parameters):
    def to_return(self):
        result = {}
        for returnable in self.returnables:
            result[returnable] = getattr(self, returnable)
        return self._filter_params(result)


class UsableChanges(Changes):
    pass


class ReportableChanges(Changes):
    pass


class Difference(object):
    def __init__(self, want, have=None):
        self.want = want
        self.have = have

    def compare(self, param):
        try:
            result = getattr(self, param)
            return result
        except AttributeError:
            return self.__default(param)

    def __default(self, param):
        attr1 = getattr(self.want, param)
        try:
            attr2 = getattr(self.have, param)
            if attr1 != attr2:
                return attr1
        except AttributeError:
            return attr1

    @property
    def description(self):
        return cmp_str_with_none(self.want.description, self.have.description)

    @property
    def app_service(self):
        return cmp_str_with_none(self.want.app_service, self.have.app_service)

    @property
    def secret(self):
        # The device never returns the secret in clear text, so there is nothing to compare.
        if self.want.secret is None or self.want.update_secret != 'always':
            return None
        return self.want.secret


class ModuleManager(object):
    def __init__(self, *args, **kwargs):
        self.module = kwargs.get('module', None)
        self.client = F5RestClient(**self.module.params)
        self.want = ModuleParameters(params=self.module.params)
        self.have = ApiParameters()
        self.changes = UsableChanges()

    def _set_changed_options(self):
        changed = {}
        for key in Parameters.updatables:
            if getattr(self.want, key) is not None:
                changed[key] = getattr(self.want, key)
        if changed:
            self.changes = UsableChanges(params=changed)

    def _update_changed_options(self):
        diff = Difference(self.want, self.have)
        updatables = Parameters.updatables
        changed = dict()
        for k in updatables:
            change = diff.compare(k)
            if change is not None:
                changed[k] = change
        if changed:
            self.changes = UsableChanges(params=changed)
            return True
        return False

    def should_update(self):
        result = self._update_changed_options()
        if result:
            return True
        return False

    def exec_module(self):
        start = datetime.now().isoformat()
        version = tmos_version(self.client)
        changed = False
        result = dict()
        state = self.want.state

        if state == "present":
            changed = self.present()
        elif state == "absent":
            changed = self.absent()

        reportable = ReportableChanges(params=self.changes.to_return())
        changes = reportable.to_return()
        result.update(**changes)
        result.update(dict(changed=changed))
        self._announce_deprecations(result)
        send_teem(start, self.client, self.module, version)
        return result

    def _announce_deprecations(self, result):
        warnings = result.pop('__warnings', [])
        for warning in warnings:
            self.client.module.deprecate(
                msg=warning['msg'],
                version=warning['version']
            )

    def present(self):
        if self.exists():
            return self.update()
        else:
            return self.create()

    def exists(self):
        errors = [401, 403, 409, 500, 501, 502, 503, 504]
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/tsig-key/{2}".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        resp = self.client.api.get(uri)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status == 404 or 'code' in response and response['code'] == 404:
            return False
        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return True

        if resp.status in errors or 'code' in response and response['code'] in errors:
            if 'message' in response:
                raise F5ModuleError(response['message'])
            else:
                raise F5ModuleError(resp.content)

    def update(self):
        self.have = self.read_current_from_device()
        if not self.should_update():
            return False
        if self.module.check_mode:
            return True
        self.update_on_device()
        return True

    def remove(self):
        if self.module.check_mode:
            return True
        self.remove_from_device()
        if self.exists():
            raise F5ModuleError("Failed to delete the resource.")
        return True

    def create(self):
        if self.want.secret is None:
            raise F5ModuleError(
                "The 'secret' parameter is required when creating a TSIG key."
            )
        self._set_changed_options()
        if self.module.check_mode:
            return True
        self.create_on_device()
        return True

    def create_on_device(self):
        params = self.changes.api_params()
        params['name'] = self.want.name
        params['partition'] = self.want.partition
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/tsig-key/".format(
            self.client.provider['server'],
            self.client.provider['server_port']
        )
        resp = self.client.api.post(uri, json=params)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return True
        raise F5ModuleError(resp.content)

    def update_on_device(self):
        params = self.changes.api_params()
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/tsig-key/{2}".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        resp = self.client.api.patch(uri, json=params)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return True
        raise F5ModuleError(resp.content)

    def absent(self):
        if self.exists():
            return self.remove()
        return False

    def remove_from_device(self):
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/tsig-key/{2}".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        response = self.client.api.delete(uri)
        if response.status == 200:
            return True
        raise F5ModuleError(response.content)

    def read_current_from_device(self):
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/tsig-key/{2}".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        resp = self.client.api.get(uri)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return ApiParameters(params=response)
        raise F5ModuleError(resp.content)


class ArgumentSpec(object):
    def __init__(self):
        self.supports_check_mode = True
        argument_spec = dict(
            name=dict(required=True),
            algorithm=dict(
                choices=['hmacmd5', 'hmacsha1', 'hmacsha256']
            ),
            secret=dict(no_log=True),
            update_secret=dict(
                default='on_create',
                choices=['always', 'on_create']
            ),
            description=dict(),
            app_service=dict(),
            state=dict(
                default='present',
                choices=['present', 'absent']
            ),
            partition=dict(
                default='Common',
                fallback=(env_fallback, ['F5_PARTITION'])
            )
        )
        self.argument_spec = {}
        self.argument_spec.update(f5_argument_spec)
        self.argument_spec.update(argument_spec)


def main():
    spec = ArgumentSpec()

    module = AnsibleModule(
        argument_spec=spec.argument_spec,
        supports_check_mode=spec.supports_check_mode,
    )

    try:
        mm = ModuleManager(module=module)
        results = mm.exec_module()
        module.exit_json(**results)
    except F5ModuleError as ex:
        module.fail_json(msg=str(ex))


if __name__ == '__main__':
    main()
