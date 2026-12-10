#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
__metaclass__ = type


DOCUMENTATION = r'''
---
module: bigip_dns_cache_transparent
short_description: Manage transparent DNS cache configuration on a BIG-IP
description:
  - Manage the transparent DNS cache configuration on BIG-IP devices.
  - A transparent cache does not resolve names recursively. It relies on another DNS resource for that.
version_added: "1.43.0"
options:
  name:
    description:
      - Specifies the name of the cache.
    type: str
    required: True
  description:
    description:
      - Specifies a user-defined description of the cache.
      - To remove the description, specify an empty string or C(none).
    type: str
  app_service:
    description:
      - Specifies the name of the application service to which the cache belongs.
      - If the C(strict-updates) option is enabled on the application service that owns
        the cache, only that application service can modify or delete the cache.
      - To remove the cache from its application service, specify an empty string
        or C(none).
    type: str
  answer_default_zones:
    description:
      - Specifies whether the system answers DNS queries for the default
        zones localhost, reverse 127.0.0.1 and ::1, and AS112.
      - When creating a new transparent cache, if this parameter is not specified, the
        default is C(false).
    type: bool
  local_zones:
    description:
      - Zones for which the cache gives authoritative answers.
      - This is intended for small, simple authoritative data configurations.
      - The resource records of a zone cannot be set through the REST API, so they are not managed
        by this module. When the zones are changed, any resource records already configured on
        them, for example with tmsh, are removed.
      - To remove all local zones, specify an empty list, an empty string, or C(none).
    suboptions:
      name:
        description:
          - Specifies the fully qualified name of the zone. It should be the apex of the zone.
        type: str
      type:
        description:
          - Specifies how a query that does not match a record in the zone is handled.
          - When C(deny), the query is dropped.
          - When C(refuse), a REFUSED response is sent.
          - When C(static), a NODATA or NXDOMAIN response is sent.
          - When C(transparent), regular cache operation is performed, except for names that
            would result in NODATA.
          - When C(type-transparent), the behavior is the same as C(transparent), but NODATA
            is not returned.
          - When C(redirect), queries for names beneath the zone are answered with the
            records of the zone.
          - When creating a new zone, if this value is not specified, the default is C(transparent).
        type: str
        choices:
          - deny
          - refuse
          - static
          - transparent
          - type-transparent
          - redirect
    type: raw
  msg_cache_size:
    description:
      - Specifies the maximum size, in bytes, of the DNS message cache.
      - The value applies to each TMM process, so a platform with several TMMs uses
        that amount of memory for each of them.
      - When creating a new transparent cache, if this parameter is not specified, the
        default is C(1048576).
    type: int
  response_policy_zones:
    description:
      - Response policy zones used by the cache.
      - Only a DNS Express zone that is configured as a response policy zone can be used.
      - The BIG-IP currently allows only a single response policy zone per cache.
      - To remove all response policy zones, specify an empty list, an empty string,
        or C(none).
    suboptions:
      name:
        description:
          - Specifies the name of the response policy zone.
        type: str
      action:
        description:
          - Specifies the action to take when a query matches the zone.
          - When C(nxdomain), an NXDOMAIN response is sent to the client.
          - When C(walled-garden), the response contains a CNAME to the walled garden zone.
          - When creating a new response policy zone, if this value is not specified, the
            default is C(nxdomain).
        type: str
        choices:
          - nxdomain
          - walled-garden
      walled_garden:
        description:
          - Specifies the name of a local zone of this cache that contains the A or AAAA
            records used in the response.
          - Used when C(action) is C(walled-garden).
          - This must be the name of a zone already present in C(local_zones), either from
            a previous task or set in the same task. When both C(local_zones) and
            C(response_policy_zones) are changed in the same task, C(local_zones) is applied
            first when creating the cache, and last when updating it, because the device does
            not allow a C(walled_garden) entry to reference a local zone that does not yet
            exist, nor does it allow removing or changing the type of a local zone that is
            still referenced by an existing response policy zone.
        type: str
      logs_and_stats_only:
        description:
          - When C(true), the action is not enforced, but the logs and statistics are updated
            as if it were.
        type: bool
    type: raw
  rrset_cache_size:
    description:
      - Specifies the maximum size, in bytes, of the resource record set cache.
      - The value applies to each TMM process, so a platform with several TMMs uses
        that amount of memory for each of them.
      - When creating a new transparent cache, if this parameter is not specified, the
        default is C(10485760).
    type: int
  rrset_rotate:
    description:
      - Specifies the method used to rotate the resource records of cached responses.
      - When C(none), the order of the resource records is not modified.
      - When C(query-id), the order of the resource records depends on the query ID of the client.
      - When creating a new transparent cache, if this parameter is not specified, the
        default is C(none).
    type: str
    choices:
      - none
      - query-id
  state:
    description:
      - When C(present), ensures the resource exists.
      - When C(absent), ensures the resource is removed.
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
- name: Create a transparent DNS cache
  bigip_dns_cache_transparent:
    name: foo
    answer_default_zones: true
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Create a transparent DNS cache that sets every available property
  bigip_dns_cache_transparent:
    name: full_transparent
    description: Transparent cache in front of the corporate resolvers
    answer_default_zones: true
    msg_cache_size: 2097152
    rrset_cache_size: 20971520
    rrset_rotate: query-id
    local_zones:
      - name: internal.example.net
        type: static
      - name: landing.example.net
        type: transparent
    response_policy_zones:
      - name: tracking_rpz
        action: walled-garden
        walled_garden: landing.example.net
        logs_and_stats_only: true
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Change the cache sizes and remove the description
  bigip_dns_cache_transparent:
    name: full_transparent
    msg_cache_size: 4194304
    rrset_cache_size: 41943040
    description: none
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Remove all local zones and response policy zones
  bigip_dns_cache_transparent:
    name: full_transparent
    local_zones: none
    response_policy_zones: none
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Remove a transparent DNS cache
  bigip_dns_cache_transparent:
    name: full_transparent
    state: absent
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost
'''

RETURN = r'''
description:
  description: The description of the cache.
  returned: changed
  type: str
  sample: Transparent cache in front of the corporate resolvers
app_service:
  description: The application service to which the cache belongs.
  returned: changed
  type: str
  sample: /Common/good_service.app/good_service
answer_default_zones:
  description: Whether the cache answers queries for the default zones, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'yes'
local_zones:
  description: The local zones of the cache.
  returned: changed
  type: list
  sample: [{'name': 'internal.example.net', 'type': 'static'}]
msg_cache_size:
  description: The maximum size, in bytes, of the DNS message cache.
  returned: changed
  type: int
  sample: 2097152
response_policy_zones:
  description: The response policy zones of the cache.
  returned: changed
  type: list
  sample: [{'name': '/Common/blocklist_rpz', 'action': 'nxdomain'}]
rrset_cache_size:
  description: The maximum size, in bytes, of the resource record set cache.
  returned: changed
  type: int
  sample: 20971520
rrset_rotate:
  description: The method used to rotate the resource records of cached responses.
  returned: changed
  type: str
  sample: query-id
'''
from datetime import datetime
from ansible.module_utils.basic import (
    AnsibleModule, env_fallback
)

from ..module_utils.common import (
    F5ModuleError, AnsibleF5Parameters, f5_argument_spec
)
from ..module_utils.dns_cache import (
    DnsCacheApiParameters, DnsCacheDifference, DnsCacheManager, DnsCacheModuleParameters,
    DnsCacheUsableChanges, LOCAL_ZONE_TYPES, RESPONSE_POLICY_ACTIONS, ROTATE_METHODS
)
from ..module_utils.icontrol import tmos_version
from ..module_utils.teem import send_teem


class Parameters(AnsibleF5Parameters):
    api_map = {
        'answerDefaultZones': 'answer_default_zones',
        'appService': 'app_service',
        'localZones': 'local_zones',
        'msgCacheSize': 'msg_cache_size',
        'responsePolicyZones': 'response_policy_zones',
        'rrsetCacheSize': 'rrset_cache_size',
        'rrsetRotate': 'rrset_rotate',
    }

    api_attributes = [
        'answerDefaultZones',
        'appService',
        'description',
        'localZones',
        'msgCacheSize',
        'responsePolicyZones',
        'rrsetCacheSize',
        'rrsetRotate',
    ]

    returnables = [
        'answer_default_zones',
        'app_service',
        'description',
        'local_zones',
        'msg_cache_size',
        'response_policy_zones',
        'rrset_cache_size',
        'rrset_rotate',
    ]

    updatables = list(returnables)


class ApiParameters(DnsCacheApiParameters, Parameters):
    pass


class ModuleParameters(DnsCacheModuleParameters, Parameters):
    pass


class Changes(Parameters):
    def to_return(self):
        # NOTE: Uses self._values directly (not getattr(self, returnable)) so that
        # wire-format-only property overrides on UsableChanges (which convert the
        # friendly dict shape into the API payload shape) do not leak into the
        # user-facing RETURN values computed from this method.
        result = {}
        for returnable in self.returnables:
            result[returnable] = self._values[returnable]
        return self._filter_params(result)


class UsableChanges(DnsCacheUsableChanges, Changes):
    pass


class ReportableChanges(Changes):
    pass


class Difference(DnsCacheDifference):
    pass


class ModuleManager(DnsCacheManager):
    endpoint = 'transparent'
    parameters = Parameters
    module_parameters = ModuleParameters
    api_parameters = ApiParameters
    usable_changes = UsableChanges
    reportable_changes = ReportableChanges
    difference = Difference

    def exec_module(self):
        start = datetime.now().isoformat()
        version = tmos_version(self.client)
        result = self.run()
        send_teem(start, self.client, self.module, version)
        return result


class ArgumentSpec(object):
    def __init__(self):
        self.supports_check_mode = True
        argument_spec = dict(
            name=dict(required=True),
            description=dict(),
            app_service=dict(),
            answer_default_zones=dict(type='bool'),
            local_zones=dict(
                type='raw',
                options=dict(
                    name=dict(),
                    type=dict(choices=LOCAL_ZONE_TYPES)
                )
            ),
            msg_cache_size=dict(type='int'),
            response_policy_zones=dict(
                type='raw',
                options=dict(
                    name=dict(),
                    action=dict(choices=RESPONSE_POLICY_ACTIONS),
                    walled_garden=dict(),
                    logs_and_stats_only=dict(type='bool')
                )
            ),
            rrset_cache_size=dict(type='int'),
            rrset_rotate=dict(choices=ROTATE_METHODS),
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
