#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: bigip_gtm_global_settings_load_balancing
short_description: Manages the global load balancing settings of BIG-IP DNS
description:
  - Manages the global load balancing settings of BIG-IP DNS (GTM), including the topology settings,
    the QoS factors, and the response sent when load balancing fails.
  - These settings exist once on a device. They cannot be created or removed, only modified.
version_added: "1.43.0"
options:
  topology_longest_match:
    description:
      - When C(true), the system evaluates all topology records, and then selects the record that most specifically
        matches the IP address in an LDNS request, which is the longest match.
      - When C(false), the system selects the first record, in the order of the records, that matches the request.
      - Enabling this option makes the BIG-IP sort the topology records, and it keeps that order if the option is
        disabled again.
      - See the M(f5networks.f5_modules.bigip_gtm_topology_record) module for the C(order) of the records.
    type: bool
  topology_prefer_edns0_client_subnet:
    description:
      - When C(true), the system uses the EDNS0 client subnet option of a request, if there is one, instead of the
        source address when using topology load balancing.
      - When C(false), or if the request has no client subnet option, the system uses the source address.
      - When C(false), a setting of an individual wide IP can override this option.
    type: bool
  topology_allow_zero_scores:
    description:
      - When C(true), the system may return pool members with a topology score of zero during topology load
        balancing, or during QoS load balancing when topology is enabled.
    type: bool
  ignore_path_ttl:
    description:
      - When C(true), dynamic load balancing methods can use path data even after the time-to-live (TTL)
        of the path data expires.
    type: bool
  respect_fallback_dependency:
    description:
      - When C(true), the system accepts the status of a virtual server when the load balancing mode changes
        to the mode specified by the fallback mode of the pool.
    type: bool
  verify_vs_availability:
    description:
      - When C(true), the system checks the availability of virtual servers before sending a connection to them.
    type: bool
  failure_rcode_response:
    description:
      - When C(true), the system returns an RCODE response to wide IP requests after exhausting all
        load balancing methods.
      - This affects all wide IPs, and only a more specific setting of a wide IP can override it.
      - The response is an authoritative empty answer for record requests.
    type: bool
  failure_rcode:
    description:
      - Specifies the DNS RCODE used when C(failure_rcode_response) is C(true).
      - If C(failure_rcode_ttl) is not zero, only the authority section of a C(noerror) or C(nxdomain) response
        includes an SOA record.
    type: str
    choices:
      - noerror
      - formerr
      - servfail
      - nxdomain
      - notimpl
      - refused
  failure_rcode_ttl:
    description:
      - Specifies the negative caching TTL of the SOA record of the RCODE response.
      - A value of C(0) means that no SOA record is included, so the response is not cached.
    type: int
  qos_factor_bps:
    description:
      - Specifies the weight of the bits per second factor when determining QoS load balancing selections.
    type: int
  qos_factor_hit_ratio:
    description:
      - Specifies the weight of the hit ratio factor when determining QoS load balancing selections.
    type: int
  qos_factor_hops:
    description:
      - Specifies the weight of the hops factor when determining QoS load balancing selections.
    type: int
  qos_factor_link_capacity:
    description:
      - Specifies the weight of the link capacity factor when determining QoS load balancing selections.
    type: int
  qos_factor_packet_rate:
    description:
      - Specifies the weight of the packet rate factor when determining QoS load balancing selections.
    type: int
  qos_factor_rtt:
    description:
      - Specifies the weight of the round trip time factor when determining QoS load balancing selections.
    type: int
  qos_factor_topology:
    description:
      - Specifies the weight of the topology factor when determining QoS load balancing selections.
    type: int
  qos_factor_vs_capacity:
    description:
      - Specifies the weight of the virtual server capacity factor when determining QoS load balancing selections.
    type: int
  qos_factor_vs_score:
    description:
      - Specifies the weight of the virtual server score factor when determining QoS load balancing selections.
    type: int
extends_documentation_fragment: f5networks.f5_modules.f5
author:
  - Custom F5 Module (@f5networks)
'''

EXAMPLES = r'''
- name: Evaluate the topology records in order instead of by longest match
  bigip_gtm_global_settings_load_balancing:
    topology_longest_match: false
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Prefer the EDNS0 client subnet for topology load balancing and refuse failed requests
  bigip_gtm_global_settings_load_balancing:
    topology_prefer_edns0_client_subnet: true
    topology_allow_zero_scores: false
    failure_rcode_response: true
    failure_rcode: refused
    failure_rcode_ttl: 30
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Change the QoS factors
  bigip_gtm_global_settings_load_balancing:
    qos_factor_topology: 20
    qos_factor_rtt: 5000
    qos_factor_hops: 50
    qos_factor_bps: 500000
    qos_factor_hit_ratio: 8000
    qos_factor_packet_rate: 8000
    qos_factor_link_capacity: 2
    qos_factor_vs_capacity: 2
    qos_factor_vs_score: 2
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Change the behavior of load balancing with dynamic data
  bigip_gtm_global_settings_load_balancing:
    ignore_path_ttl: true
    respect_fallback_dependency: true
    verify_vs_availability: false
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost
'''

RETURN = r'''
topology_longest_match:
  description: Whether the longest matching topology record is selected.
  returned: changed
  type: bool
  sample: false
topology_prefer_edns0_client_subnet:
  description: Whether the EDNS0 client subnet is preferred over the source address.
  returned: changed
  type: bool
  sample: true
topology_allow_zero_scores:
  description: Whether pool members with a topology score of zero may be returned.
  returned: changed
  type: bool
  sample: false
ignore_path_ttl:
  description: Whether path data is used after its TTL expires.
  returned: changed
  type: bool
  sample: true
respect_fallback_dependency:
  description: Whether the virtual server status is accepted on a change to the fallback mode.
  returned: changed
  type: bool
  sample: true
verify_vs_availability:
  description: Whether the availability of virtual servers is checked.
  returned: changed
  type: bool
  sample: false
failure_rcode_response:
  description: Whether an RCODE response is returned after exhausting all load balancing methods.
  returned: changed
  type: bool
  sample: true
failure_rcode:
  description: The DNS RCODE of the response.
  returned: changed
  type: str
  sample: refused
failure_rcode_ttl:
  description: The negative caching TTL of the SOA record of the RCODE response.
  returned: changed
  type: int
  sample: 30
qos_factor_bps:
  description: The weight of the bits per second factor.
  returned: changed
  type: int
  sample: 500000
qos_factor_hit_ratio:
  description: The weight of the hit ratio factor.
  returned: changed
  type: int
  sample: 8000
qos_factor_hops:
  description: The weight of the hops factor.
  returned: changed
  type: int
  sample: 50
qos_factor_link_capacity:
  description: The weight of the link capacity factor.
  returned: changed
  type: int
  sample: 2
qos_factor_packet_rate:
  description: The weight of the packet rate factor.
  returned: changed
  type: int
  sample: 8000
qos_factor_rtt:
  description: The weight of the round trip time factor.
  returned: changed
  type: int
  sample: 5000
qos_factor_topology:
  description: The weight of the topology factor.
  returned: changed
  type: int
  sample: 20
qos_factor_vs_capacity:
  description: The weight of the virtual server capacity factor.
  returned: changed
  type: int
  sample: 2
qos_factor_vs_score:
  description: The weight of the virtual server score factor.
  returned: changed
  type: int
  sample: 2
'''

from datetime import datetime
from ansible.module_utils.basic import AnsibleModule

from ..module_utils.bigip import F5RestClient
from ..module_utils.common import (
    F5ModuleError, AnsibleF5Parameters, f5_argument_spec
)
from ..module_utils.icontrol import module_provisioned, tmos_version
from ..module_utils.teem import send_teem

# The BIG-IP stores these settings as yes/no or as enabled/disabled.
# option name: (REST name, value of true, value of false)
FLAGS = dict(
    topology_longest_match=('topologyLongestMatch', 'yes', 'no'),
    topology_prefer_edns0_client_subnet=('topologyPreferEdns0ClientSubnet', 'enabled', 'disabled'),
    topology_allow_zero_scores=('topologyAllowZeroScores', 'yes', 'no'),
    ignore_path_ttl=('ignorePathTtl', 'yes', 'no'),
    respect_fallback_dependency=('respectFallbackDependency', 'yes', 'no'),
    verify_vs_availability=('verifyVsAvailability', 'yes', 'no'),
    failure_rcode_response=('failureRcodeResponse', 'enabled', 'disabled'),
)

# option name: REST name
VALUES = dict(
    failure_rcode='failureRcode',
    failure_rcode_ttl='failureRcodeTtl',
    qos_factor_bps='qosFactorBps',
    qos_factor_hit_ratio='qosFactorHitRatio',
    qos_factor_hops='qosFactorHops',
    qos_factor_link_capacity='qosFactorLinkCapacity',
    qos_factor_packet_rate='qosFactorPacketRate',
    qos_factor_rtt='qosFactorRtt',
    qos_factor_topology='qosFactorTopology',
    qos_factor_vs_capacity='qosFactorVsCapacity',
    qos_factor_vs_score='qosFactorVsScore',
)

OPTIONS = list(FLAGS) + list(VALUES)
REST_NAMES = dict((option, rest) for option, (rest, true, false) in FLAGS.items())
REST_NAMES.update(VALUES)
FAILURE_RCODES = ['noerror', 'formerr', 'servfail', 'nxdomain', 'notimpl', 'refused']


class Parameters(AnsibleF5Parameters):
    api_map = dict((rest, option) for option, rest in REST_NAMES.items())

    api_attributes = list(REST_NAMES.values())

    returnables = OPTIONS

    updatables = OPTIONS


def _flag_from_device(option, true_value):
    def getter(self):
        value = self._values[option]
        if value is None:
            return None
        return value == true_value
    return property(getter)


class ApiParameters(Parameters):
    pass


class ModuleParameters(Parameters):
    pass


for _option, (_rest, _true, _false) in FLAGS.items():
    setattr(ApiParameters, _option, _flag_from_device(_option, _true))


class ReportableChanges(Parameters):
    def to_return(self):
        result = dict((option, getattr(self, option)) for option in self.returnables)
        return self._filter_params(result)


class Difference(object):
    def __init__(self, want, have=None):
        self.want = want
        self.have = have

    def compare(self, param):
        want = getattr(self.want, param)
        if want is None:
            return None
        if want != getattr(self.have, param):
            return want


class ModuleManager(object):
    def __init__(self, *args, **kwargs):
        self.module = kwargs.get('module', None)
        self.client = F5RestClient(**self.module.params)
        self.want = ModuleParameters(params=self.module.params)
        self.have = ApiParameters()
        self.changes = dict()

    def _update_changed_options(self):
        diff = Difference(self.want, self.have)
        changed = dict()
        for option in Parameters.updatables:
            change = diff.compare(option)
            if change is not None:
                changed[option] = change
        self.changes = changed
        return bool(changed)

    def _announce_deprecations(self, result):
        warnings = result.pop('__warnings', [])
        for warning in warnings:
            self.client.module.deprecate(
                msg=warning['msg'],
                version=warning['version']
            )

    def exec_module(self):
        start = datetime.now().isoformat()
        version = tmos_version(self.client)
        if not module_provisioned(self.client, 'gtm'):
            raise F5ModuleError(
                "GTM must be provisioned to use this module."
            )
        result = dict()

        changed = self.update()

        result.update(**ReportableChanges(params=self.changes).to_return())
        result.update(dict(changed=changed))
        self._announce_deprecations(result)
        send_teem(start, self.client, self.module, version)
        return result

    def update(self):
        self.have = self.read_current_from_device()
        if not self._update_changed_options():
            return False
        if self.module.check_mode:
            return True
        self.update_on_device()
        return True

    def payload(self):
        result = dict()
        for option, value in self.changes.items():
            if option in FLAGS:
                rest, true_value, false_value = FLAGS[option]
                result[rest] = true_value if value else false_value
            else:
                result[REST_NAMES[option]] = value
        return result

    def uri(self):
        return "https://{0}:{1}/mgmt/tm/gtm/global-settings/load-balancing".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
        )

    def update_on_device(self):
        resp = self.client.api.patch(self.uri(), json=self.payload())
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return True
        raise F5ModuleError(resp.content)

    def read_current_from_device(self):
        resp = self.client.api.get(self.uri())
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
        argument_spec = dict((option, dict(type='bool')) for option in FLAGS)
        argument_spec.update(dict(
            (option, dict(type='int'))
            for option in VALUES if option != 'failure_rcode'
        ))
        argument_spec['failure_rcode'] = dict(choices=FAILURE_RCODES)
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
