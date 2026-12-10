#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: bigip_gtm_prober_pool
short_description: Manages F5 BIG-IP GTM prober pools
description:
  - Manages F5 BIG-IP DNS/GTM prober pools and their member servers via iControl REST.
version_added: "1.43.0"
options:
  name:
    description:
      - Specifies the name of the GTM prober pool.
    type: str
    required: True
  partition:
    description:
      - Device partition to manage resources on.
    type: str
    default: Common
  description:
    description:
      - User-defined description of the prober pool.
    type: str
  lb_method:
    description:
      - Specifies the load balancing mode used to select a prober from the pool.
      - If not specified, a new pool uses the device default (C(global-availability)) and an existing pool keeps its current value.
    type: str
    choices:
      - global-availability
      - round-robin
  members:
    description:
      - Specifies the BIG-IP GTM servers assigned to this prober pool.
      - Each entry is either a server name, or a dict with the keys C(server) (or C(name)), C(order),
        C(description), and C(state).
      - C(order) defaults to the entry's position in the list. C(state) is C(enabled) (default) or C(disabled).
      - When omitted, existing members are left unchanged. When set to an empty list, all members are removed.
    type: list
    elements: raw
  state:
    description:
      - When C(present) or C(enabled), ensures the prober pool exists and is enabled.
      - When C(disabled), ensures the prober pool exists and is disabled.
      - When C(absent), ensures the prober pool is removed.
    type: str
    choices:
      - present
      - absent
      - enabled
      - disabled
    default: present
extends_documentation_fragment: f5networks.f5_modules.f5
author:
  - Custom F5 Module (@f5networks)
'''

EXAMPLES = r'''
- name: Create GTM Prober Pool with ordered members
  f5networks.f5_modules.bigip_gtm_prober_pool:
    name: dc_east_prober_pool
    partition: Common
    description: "Deterministic prober pool for DC East"
    lb_method: global-availability
    members:
      - server: /Common/gtm_east_01
        order: 0
        state: enabled
      - server: /Common/gtm_west_01
        order: 1
        state: enabled
    state: present
    provider:
      server: lb.mydomain.com
      user: admin
      password: secret
      validate_certs: false
  delegate_to: localhost
'''

RETURN = r'''
lb_method:
  description: Load balancing method configured on the prober pool.
  returned: changed
  type: str
  sample: global-availability
enabled:
  description: Whether the prober pool is enabled.
  returned: changed
  type: bool
  sample: true
members:
  description: List of members configured in the prober pool.
  returned: changed
  type: list
  sample: [{'name': '/Common/gtm_east_01', 'order': 0, 'enabled': True}]
description:
  description: The description of the prober pool.
  returned: changed
  type: str
  sample: Deterministic prober pool for DC East
'''

from datetime import datetime
from ansible.module_utils.basic import (
    AnsibleModule, env_fallback
)
from ansible.module_utils.six import string_types

from ..module_utils.bigip import F5RestClient
from ..module_utils.common import (
    F5ModuleError, AnsibleF5Parameters, transform_name, f5_argument_spec, fq_name
)
from ..module_utils.compare import cmp_str_with_none
from ..module_utils.icontrol import tmos_version
from ..module_utils.teem import send_teem


class Parameters(AnsibleF5Parameters):
    api_map = {
        'loadBalancingMode': 'lb_method',
        'membersReference': 'members',
    }

    api_attributes = [
        'description',
        'disabled',
        'enabled',
        'loadBalancingMode',
        'members',
    ]

    returnables = [
        'description',
        'lb_method',
        'members',
        'enabled',
    ]

    updatables = [
        'description',
        'lb_method',
        'members',
        'enabled',
    ]


class ApiParameters(Parameters):
    @property
    def enabled(self):
        if self._values['disabled'] or self._values['enabled'] is False:
            return False
        return True

    @property
    def members(self):
        if self._values['members'] is None:
            return None
        items = self._values['members']
        if isinstance(items, dict) and 'items' in items:
            items = items['items']
        result = []
        for item in items:
            name = fq_name(item.get('partition', 'Common'), item.get('name'))
            order = item.get('order', 0)
            # A member is disabled only when the device says so explicitly; a missing key means enabled.
            enabled = not (item.get('disabled') or item.get('enabled') is False)
            desc = item.get('description')
            entry = {
                'name': name,
                'order': int(order),
                'enabled': enabled,
            }
            if desc:
                entry['description'] = desc
            result.append(entry)
        return sorted(result, key=lambda k: (k['order'], k['name']))


class ModuleParameters(Parameters):
    @property
    def enabled(self):
        if self._values['state'] == 'disabled':
            return False
        elif self._values['state'] in ['present', 'enabled']:
            return True
        return None

    @property
    def members(self):
        if self._values['members'] is None:
            return None
        result = []
        for idx, item in enumerate(self._values['members']):
            if isinstance(item, string_types):
                result.append({
                    'name': fq_name(self.partition, item),
                    'order': idx,
                    'enabled': True,
                })
            elif isinstance(item, dict):
                srv = item.get('server') or item.get('name')
                if not srv:
                    raise F5ModuleError("Each member dict must specify 'server' or 'name'.")
                order = item.get('order', idx)
                state = item.get('state', 'enabled')
                if state not in ['enabled', 'disabled']:
                    raise F5ModuleError("Member 'state' must be 'enabled' or 'disabled', not '{0}'.".format(state))
                entry = {
                    'name': fq_name(self.partition, srv),
                    'order': int(order),
                    'enabled': state == 'enabled',
                }
                if item.get('description'):
                    entry['description'] = item['description']
                result.append(entry)
            else:
                raise F5ModuleError("Each member must be a server name or a dict, not '{0}'.".format(item))
        return sorted(result, key=lambda k: (k['order'], k['name']))


class Changes(Parameters):
    def to_return(self):
        result = {}
        for returnable in self.returnables:
            result[returnable] = self._values[returnable]
        return self._filter_params(result)


class UsableChanges(Changes):
    @property
    def enabled(self):
        if self._values['enabled'] is True:
            return True
        return None

    @property
    def disabled(self):
        if self._values['enabled'] is False:
            return True
        return None

    @property
    def members(self):
        if self._values['members'] is None:
            return None
        api_members = []
        for item in self._values['members']:
            m = {
                'name': item['name'],
                'order': item['order'],
            }
            if item.get('enabled', True):
                m['enabled'] = True
            else:
                m['disabled'] = True
            if 'description' in item:
                m['description'] = item['description']
            api_members.append(m)
        return api_members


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
    def members(self):
        if self.want.members is None:
            return None
        if self._members_match(self.want.members, self.have.members or []):
            return None
        return self.want.members

    @staticmethod
    def _members_match(want, have):
        if len(want) != len(have):
            return False
        have_by_name = dict((m['name'], m) for m in have)
        for w in want:
            h = have_by_name.get(w['name'])
            if h is None or h['order'] != w['order'] or h['enabled'] != w['enabled']:
                return False
            # Only compare descriptions the user asked for, so a device-side description is not churn.
            if 'description' in w and w['description'] != h.get('description'):
                return False
        return True


class ModuleManager(object):
    def __init__(self, *args, **kwargs):
        self.module = kwargs.get('module', None)
        self.client = F5RestClient(**self.module.params)
        self.want = ModuleParameters(params=self.module.params)
        self.have = ApiParameters()
        self.changes = UsableChanges()

    def _set_changed_options(self):
        changed = {}
        for key in Parameters.returnables:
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

    def exec_module(self):
        start = datetime.now().isoformat()
        version = tmos_version(self.client)
        changed = False
        result = dict()
        state = self.want.state

        if state in ['present', 'enabled', 'disabled']:
            changed = self.present()
        elif state == 'absent':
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
            self.module.deprecate(
                msg=warning['msg'],
                version=warning['version']
            )

    def present(self):
        if self.exists():
            return self.update()
        else:
            return self.create()

    def absent(self):
        if self.exists():
            return self.remove()
        return False

    def should_update(self):
        result = self._update_changed_options()
        if result:
            return True
        return False

    def update(self):
        self.have = self.read_current_from_device()
        if not self.should_update():
            return False
        if self.module.check_mode:
            return True
        self.update_on_device()
        return True

    def create(self):
        self._set_changed_options()
        if self.module.check_mode:
            return True
        self.create_on_device()
        return True

    def remove(self):
        if self.module.check_mode:
            return True
        self.remove_from_device()
        if self.exists():
            raise F5ModuleError("Failed to delete the GTM prober pool.")
        return True

    def exists(self):
        uri = "https://{0}:{1}/mgmt/tm/gtm/prober-pool/{2}".format(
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

        raise F5ModuleError(response.get('message', str(response)))

    def create_on_device(self):
        params = self.changes.api_params()
        params['name'] = self.want.name
        params['partition'] = self.want.partition
        uri = "https://{0}:{1}/mgmt/tm/gtm/prober-pool/".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
        )
        resp = self.client.api.post(uri, json=params)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status >= 400 or ('code' in response and response['code'] >= 400):
            raise F5ModuleError(response.get('message', resp.content))

    def update_on_device(self):
        params = self.changes.api_params()
        uri = "https://{0}:{1}/mgmt/tm/gtm/prober-pool/{2}".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        resp = self.client.api.patch(uri, json=params)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status >= 400 or ('code' in response and response['code'] >= 400):
            raise F5ModuleError(response.get('message', resp.content))

    def remove_from_device(self):
        uri = "https://{0}:{1}/mgmt/tm/gtm/prober-pool/{2}".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        response = self.client.api.delete(uri)
        if response.status == 200:
            return True
        raise F5ModuleError(response.content)

    def read_current_from_device(self):
        uri = "https://{0}:{1}/mgmt/tm/gtm/prober-pool/{2}?expandSubcollections=true".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            transform_name(self.want.partition, self.want.name)
        )
        resp = self.client.api.get(uri)
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status >= 400 or ('code' in response and response['code'] >= 400):
            raise F5ModuleError(response.get('message', resp.content))
        return ApiParameters(params=response)


class ArgumentSpec(object):
    def __init__(self):
        self.supports_check_mode = True
        argument_spec = dict(
            name=dict(required=True),
            partition=dict(
                default='Common',
                fallback=(env_fallback, ['F5_PARTITION'])
            ),
            description=dict(),
            lb_method=dict(
                choices=['global-availability', 'round-robin']
            ),
            members=dict(type='list', elements='raw'),
            state=dict(
                default='present',
                choices=['present', 'absent', 'enabled', 'disabled']
            ),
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
