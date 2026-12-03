# -*- coding: utf-8 -*-
#
# Copyright (c) 2026 F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import pytest
import sys

if sys.version_info < (2, 7):
    pytestmark = pytest.mark.skip("F5 Ansible modules require Python >= 2.7")

from ansible.module_utils import basic
from ansible.module_utils.basic import AnsibleModule

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_prober_pool import (
    ApiParameters, ModuleParameters, ModuleManager, ArgumentSpec, UsableChanges, Difference, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


PROVIDER = dict(server='localhost', password='password', user='admin')


class FakeResponse(object):
    def __init__(self, status=200, body=None):
        self.status = status
        self.content = body
        self._body = body or {}

    def json(self):
        return self._body


class FakeBadJson(FakeResponse):
    def json(self):
        raise ValueError('not json')


def device_pool(enabled=True, members=None, description=None):
    pool = {'name': 'pool1', 'partition': 'Common', 'enabled': enabled}
    if not enabled:
        pool.pop('enabled')
        pool['disabled'] = True
    if description is not None:
        pool['description'] = description
    pool['membersReference'] = {'items': members or []}
    return pool


def device_member(name, order=0, enabled=True, description=None):
    m = {'name': name, 'partition': 'Common', 'order': order}
    if not enabled:
        m['disabled'] = True
    if description is not None:
        m['description'] = description
    return m


class TestParameters(unittest.TestCase):
    def test_module_members_string_and_dict_are_normalized(self):
        p = ModuleParameters(params=dict(
            partition='Common',
            members=[
                'gtm_a',
                dict(server='gtm_b', order=5, state='disabled', description='standby'),
            ],
        ))
        assert p.members == [
            {'name': '/Common/gtm_a', 'order': 0, 'enabled': True},
            {'name': '/Common/gtm_b', 'order': 5, 'enabled': False, 'description': 'standby'},
        ]

    def test_module_members_sorted_by_order(self):
        p = ModuleParameters(params=dict(
            partition='Common',
            members=[dict(server='b', order=1), dict(server='a', order=0)],
        ))
        assert [m['name'] for m in p.members] == ['/Common/a', '/Common/b']

    def test_module_members_invalid_state_raises(self):
        p = ModuleParameters(params=dict(partition='Common', members=[dict(server='a', state='bogus')]))
        with pytest.raises(F5ModuleError):
            p.members

    def test_api_member_without_enabled_key_is_enabled(self):
        p = ApiParameters(params=device_pool(members=[device_member('gtm_a')]))
        assert p.members == [{'name': '/Common/gtm_a', 'order': 0, 'enabled': True}]

    def test_api_member_disabled_flag_is_respected(self):
        p = ApiParameters(params=device_pool(members=[device_member('gtm_a', enabled=False)]))
        assert p.members[0]['enabled'] is False

    def test_api_pool_enabled_state(self):
        assert ApiParameters(params=device_pool(enabled=True)).enabled is True
        assert ApiParameters(params=device_pool(enabled=False)).enabled is False


class TestModuleManager(unittest.TestCase):
    def setUp(self):
        self.spec = ArgumentSpec()
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_prober_pool.tmos_version'),
            patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_prober_pool.send_teem'),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def manager(self, **args):
        set_module_args(dict(name='pool1', provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        return mm

    def test_create_pool_with_ordered_members(self):
        mm = self.manager(members=['gtm_b', dict(server='gtm_a', order=0)])
        mm.exists = Mock(return_value=False)
        mm.create_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['enabled'] is True
        assert results['members'] == [
            {'name': '/Common/gtm_a', 'order': 0, 'enabled': True},
            {'name': '/Common/gtm_b', 'order': 0, 'enabled': True},
        ]

    def test_idempotent_when_device_matches(self):
        mm = self.manager(members=['gtm_a'], description='east')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=ApiParameters(params=device_pool(
            members=[device_member('gtm_a')], description='east'
        )))
        mm.update_on_device = Mock()

        results = mm.exec_module()

        assert results['changed'] is False
        mm.update_on_device.assert_not_called()

    def test_device_description_not_churned_when_not_requested(self):
        mm = self.manager(members=[dict(server='gtm_a')])
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=ApiParameters(params=device_pool(
            members=[device_member('gtm_a', description='device-side')]
        )))
        mm.update_on_device = Mock()

        results = mm.exec_module()

        assert results['changed'] is False

    def test_disable_pool_on_existing_enabled_pool(self):
        mm = self.manager(state='disabled')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=ApiParameters(params=device_pool(enabled=True)))
        mm.update_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['enabled'] is False
        assert mm.changes.api_params() == {'disabled': True}

    def test_enable_pool_on_disabled_pool(self):
        mm = self.manager(state='enabled')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=ApiParameters(params=device_pool(enabled=False)))
        mm.update_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.changes.api_params() == {'enabled': True}

    def test_remove_members_with_empty_list(self):
        mm = self.manager(members=[])
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=ApiParameters(params=device_pool(
            members=[device_member('gtm_a')]
        )))
        mm.update_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['members'] == []

    def test_check_mode_reports_change_without_writing(self):
        set_module_args(dict(name='pool1', provider=PROVIDER, members=['gtm_a'], _ansible_check_mode=True))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=True,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        mm.exists = Mock(return_value=False)
        mm.create_on_device = Mock()

        results = mm.exec_module()

        assert results['changed'] is True
        mm.create_on_device.assert_not_called()

    def test_absent_when_pool_missing_is_noop(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=False)
        mm.remove_from_device = Mock()

        results = mm.exec_module()

        assert results['changed'] is False
        mm.remove_from_device.assert_not_called()

    def test_absent_removes_existing_pool(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.remove_from_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True
        mm.remove_from_device.assert_called_once()

    def test_create_error_status_raises(self):
        mm = self.manager()
        mm.client.api.post = Mock(return_value=FakeResponse(status=500, body={'message': 'boom'}))
        with pytest.raises(F5ModuleError) as err:
            mm.create_on_device()
        assert 'boom' in str(err.value)

    def test_update_conflict_raises(self):
        mm = self.manager(description='x')
        mm.client.api.patch = Mock(return_value=FakeResponse(status=409, body={'code': 409, 'message': 'conflict'}))
        with pytest.raises(F5ModuleError):
            mm.update_on_device()

    def test_update_check_mode_reports_change_without_writing(self):
        mm = self.manager(_ansible_check_mode=True, description='new')
        mm.exists = Mock(return_value=True)
        mm.read_current_from_device = Mock(return_value=ApiParameters(params=device_pool(description='old')))
        mm.update_on_device = Mock()

        results = mm.exec_module()

        assert results['changed'] is True
        mm.update_on_device.assert_not_called()

    def test_absent_check_mode_does_not_delete(self):
        mm = self.manager(_ansible_check_mode=True, state='absent')
        mm.exists = Mock(return_value=True)
        mm.remove_from_device = Mock()

        results = mm.exec_module()

        assert results['changed'] is True
        mm.remove_from_device.assert_not_called()

    def test_absent_raises_when_pool_still_exists_after_delete(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=True)
        mm.remove_from_device = Mock(return_value=True)
        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_exists_false_on_404(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=404, body={'code': 404}))
        assert mm.exists() is False

    def test_exists_true_on_200(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={}))
        assert mm.exists() is True

    def test_exists_error_status_raises_device_message(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=500, body={'message': 'server down'}))
        with pytest.raises(F5ModuleError) as err:
            mm.exists()
        assert 'server down' in str(err.value)

    def test_read_current_returns_device_state(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body=device_pool(description='d')))
        have = mm.read_current_from_device()
        assert have.description == 'd'
        assert have.enabled is True

    def test_read_current_error_status_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=404, body={'code': 404, 'message': 'not found'}))
        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()

    def test_non_json_response_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeBadJson(status=200))
        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()
        with pytest.raises(F5ModuleError):
            mm.exists()

    def test_read_current_error_code_in_body_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={'code': 400, 'message': 'bad'}))
        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()

    def test_create_on_device_posts_name_and_partition(self):
        mm = self.manager()
        mm.changes = UsableChanges(params={'enabled': True})
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        mm.create_on_device()

        sent = mm.client.api.post.call_args[1]['json']
        assert sent['name'] == 'pool1'
        assert sent['partition'] == 'Common'

    def test_create_and_update_non_json_response_raise(self):
        mm = self.manager(description='x')
        mm.changes = UsableChanges(params={'description': 'x'})
        mm.client.api.post = Mock(return_value=FakeBadJson(status=200))
        mm.client.api.patch = Mock(return_value=FakeBadJson(status=200))
        with pytest.raises(F5ModuleError):
            mm.create_on_device()
        with pytest.raises(F5ModuleError):
            mm.update_on_device()

    def test_create_on_device_error_status_raises(self):
        mm = self.manager()
        mm.changes = UsableChanges(params={'enabled': True})
        mm.client.api.post = Mock(return_value=FakeResponse(status=400, body={'message': 'bad request'}))
        with pytest.raises(F5ModuleError):
            mm.create_on_device()

    def test_update_on_device_success(self):
        mm = self.manager(description='x')
        mm.changes = UsableChanges(params={'description': 'x'})
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

        mm.update_on_device()

        mm.client.api.patch.assert_called_once()

    def test_remove_from_device_success(self):
        mm = self.manager(state='absent')
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))
        assert mm.remove_from_device() is True

    def test_remove_from_device_failure_raises(self):
        mm = self.manager(state='absent')
        mm.client.api.delete = Mock(return_value=FakeResponse(status=400, body=None))
        with pytest.raises(F5ModuleError):
            mm.remove_from_device()

    def test_deprecation_warnings_are_announced(self):
        mm = self.manager()
        mm.module.deprecate = Mock()
        mm._announce_deprecations({'__warnings': [{'msg': 'old option', 'version': '2.0.0'}]})
        mm.module.deprecate.assert_called_once_with(msg='old option', version='2.0.0')


class TestMain(unittest.TestCase):
    def setUp(self):
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_prober_pool.tmos_version'),
            patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_prober_pool.send_teem'),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def test_main_exits_with_results(self):
        set_module_args(dict(name='pool1', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(name='pool1', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')


class TestParameterEdges(unittest.TestCase):
    def test_api_members_none_when_absent(self):
        assert ApiParameters(params={}).members is None

    def test_api_member_description_is_kept(self):
        p = ApiParameters(params=device_pool(members=[device_member('gtm_a', description='primary')]))
        assert p.members == [{'name': '/Common/gtm_a', 'order': 0, 'enabled': True, 'description': 'primary'}]

    def test_module_members_none_when_absent(self):
        assert ModuleParameters(params=dict(partition='Common')).members is None

    def test_module_member_name_key_is_accepted(self):
        p = ModuleParameters(params=dict(partition='Common', members=[dict(name='gtm_a')]))
        assert p.members == [{'name': '/Common/gtm_a', 'order': 0, 'enabled': True}]

    def test_module_member_dict_without_server_or_name_raises(self):
        p = ModuleParameters(params=dict(partition='Common', members=[dict(order=0)]))
        with pytest.raises(F5ModuleError):
            p.members

    def test_module_member_wrong_type_raises(self):
        p = ModuleParameters(params=dict(partition='Common', members=[5]))
        with pytest.raises(F5ModuleError):
            p.members

    def test_module_enabled_state_mapping(self):
        assert ModuleParameters(params=dict(state='disabled')).enabled is False
        assert ModuleParameters(params=dict(state='present')).enabled is True
        assert ModuleParameters(params=dict(state='absent')).enabled is None


class TestUsableChangesAndDifference(unittest.TestCase):
    def test_disabled_member_with_description_is_sent_as_disabled(self):
        c = UsableChanges(params={'members': [{'name': '/Common/a', 'order': 2, 'enabled': False, 'description': 'standby'}]})
        assert c.members == [{'name': '/Common/a', 'order': 2, 'disabled': True, 'description': 'standby'}]

    def test_enabled_and_disabled_flags(self):
        assert UsableChanges(params={'enabled': True}).enabled is True
        assert UsableChanges(params={'enabled': True}).disabled is None
        assert UsableChanges(params={'enabled': False}).disabled is True
        assert UsableChanges(params={'enabled': False}).enabled is None

    def test_members_none_when_not_requested(self):
        want = ModuleParameters(params=dict(partition='Common'))
        assert Difference(want, ApiParameters(params={})).compare('members') is None

    def test_description_change_detected(self):
        want = ModuleParameters(params=dict(description='new'))
        have = ApiParameters(params={'description': 'old'})
        assert Difference(want, have).compare('description') == 'new'

    def test_member_order_change_detected(self):
        want = ModuleParameters(params=dict(partition='Common', members=[dict(server='a', order=1)]))
        have = ApiParameters(params=device_pool(members=[device_member('a', order=0)]))
        assert Difference(want, have).compare('members') == want.members

    def test_member_missing_on_device_is_a_change(self):
        want = ModuleParameters(params=dict(partition='Common', members=[dict(server='a', order=0)]))
        have = ApiParameters(params=device_pool(members=[device_member('b', order=0)]))
        assert Difference(want, have).compare('members') == want.members

    def test_enabled_member_is_sent_as_enabled(self):
        c = UsableChanges(params={'members': [{'name': '/Common/a', 'order': 0, 'enabled': True}]})
        assert c.members == [{'name': '/Common/a', 'order': 0, 'enabled': True}]

    def test_member_description_change_detected(self):
        want = ModuleParameters(params=dict(partition='Common', members=[dict(server='a', order=0, description='new')]))
        have = ApiParameters(params=device_pool(members=[device_member('a', order=0, description='old')]))
        assert Difference(want, have).compare('members') == want.members

    def test_missing_have_returns_wanted_value(self):
        want = ModuleParameters(params=dict(lb_method='round-robin'))
        assert Difference(want, None).compare('lb_method') == 'round-robin'
